"""Parceiros/agentes P2P: candidatura, aprovação pelo admin (com saldo inicial exigido) e disponibilidade."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.constants import IdentityStatus
from app.core.constants_p2p import PartnerStatus
from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.core.money import q
from app.models.p2p import PartnerMethod, PartnerProfile, PaymentMethod
from app.models.user import User
from app.p2p.common import available_usdc, profile_of


def _now() -> datetime:
    return datetime.now(timezone.utc)


class PartnerService:
    def __init__(self, db: Session, settings: Settings):
        self.db, self.settings = db, settings

    # ---- catálogo de métodos (admin) ----
    CATEGORIES = ("BANK", "MOBILE_WALLET", "EWALLET", "CRYPTO")

    def create_method(self, admin: User, code: str, name: str, country: str, currency: str,
                      category: str = "BANK", network: str | None = None) -> PaymentMethod:
        if self.db.scalar(select(PaymentMethod).where(PaymentMethod.code == code)):
            raise ConflictError("Método já existe.", code="METHOD_EXISTS")
        if category not in self.CATEGORIES:
            raise UnprocessableError("Categoria inválida.", code="INVALID_CATEGORY")
        m = PaymentMethod(code=code, name=name, country=country.upper(), currency=currency.upper(),
                          category=category, network=network)
        self.db.add(m)
        self.db.flush()
        record(self.db, action="p2p.method_created", actor_id=admin.id, entity_type="payment_method", entity_id=m.id,
               details={"code": code})
        self.db.commit()
        return m

    def import_methods(self, admin: User, items: list[dict]) -> dict:
        """Importação em lote (idempotente por código): ignora os que já existem."""
        created = skipped = 0
        for it in items:
            code = str(it["code"])
            if self.db.scalar(select(PaymentMethod).where(PaymentMethod.code == code)):
                skipped += 1
                continue
            if it.get("category", "BANK") not in self.CATEGORIES:
                raise UnprocessableError(f"Categoria inválida em {code}.", code="INVALID_CATEGORY")
            self.db.add(PaymentMethod(code=code, name=it["name"], country=str(it["country"]).upper(),
                                      currency=str(it["currency"]).upper(), category=it.get("category", "BANK"),
                                      network=it.get("network")))
            created += 1
        record(self.db, action="p2p.methods_imported", actor_id=admin.id, details={"created": created})
        self.db.commit()
        return {"created": created, "skipped": skipped}

    def list_methods(self, country: str | None = None) -> list[PaymentMethod]:
        stmt = select(PaymentMethod).where(PaymentMethod.active.is_(True)).order_by(PaymentMethod.country,
                                                                                     PaymentMethod.name)
        if country:
            stmt = stmt.where(PaymentMethod.country == country.upper())
        return list(self.db.scalars(stmt))

    # ---- candidatura ----
    def apply(self, user: User) -> PartnerProfile:
        if self.settings.p2p_require_identity and user.identity_status != IdentityStatus.VERIFIED:
            raise UnprocessableError("Verifique a identidade antes de ser parceiro.", code="IDENTITY_REQUIRED")
        if profile_of(self.db, user.id):
            raise ConflictError("Já existe uma candidatura/perfil de parceiro.", code="PARTNER_EXISTS")
        p = PartnerProfile(user_id=user.id, status=PartnerStatus.APPLIED,
                           per_order_max_usdc=self.settings.p2p_max_order_usdc,
                           daily_limit_usdc=self.settings.p2p_partner_daily_limit_usdc)
        self.db.add(p)
        self.db.flush()
        record(self.db, action="p2p.partner_applied", actor_id=user.id, entity_type="partner", entity_id=p.id)
        self.db.commit()
        return p

    def _get(self, profile_id: uuid.UUID) -> PartnerProfile:
        p = self.db.get(PartnerProfile, profile_id)
        if p is None:
            raise NotFoundError("Parceiro não encontrado.")
        return p

    def approve(self, admin: User, profile_id: uuid.UUID, per_order_max: Decimal | None = None,
                daily_limit: Decimal | None = None) -> PartnerProfile:
        p = self._get(profile_id)
        if p.status == PartnerStatus.REJECTED:
            raise UnprocessableError("Candidatura rejeitada.", code="PARTNER_REJECTED")
        if p.frozen_at is not None:
            raise UnprocessableError("Parceiro com saldo congelado: liberte o saldo primeiro (com auditoria).",
                                     code="PARTNER_FROZEN")
        have = available_usdc(self.db, self.settings, p.user_id)
        need = self.settings.p2p_partner_min_balance_usdc
        if have < need:
            raise UnprocessableError(f"Saldo USDC insuficiente: exigido {need}, disponível {have}.",
                                     code="PARTNER_MIN_BALANCE")
        p.status, p.reviewed_by, p.reviewed_at, p.reason = PartnerStatus.ACTIVE, admin.id, _now(), None
        if per_order_max is not None:
            p.per_order_max_usdc = q(per_order_max)
        if daily_limit is not None:
            p.daily_limit_usdc = q(daily_limit)
        record(self.db, action="p2p.partner_approved", actor_id=admin.id, entity_type="partner", entity_id=p.id)
        self.db.commit()
        return p

    def reject(self, admin: User, profile_id: uuid.UUID, reason: str) -> PartnerProfile:
        p = self._get(profile_id)
        p.status, p.online, p.reviewed_by, p.reviewed_at, p.reason = (PartnerStatus.REJECTED, False, admin.id,
                                                                       _now(), reason[:255])
        record(self.db, action="p2p.partner_rejected", actor_id=admin.id, entity_type="partner", entity_id=p.id,
               details={"reason": reason[:255]})
        self.db.commit()
        return p

    def suspend(self, admin: User, profile_id: uuid.UUID, reason: str) -> PartnerProfile:
        p = self._get(profile_id)
        p.status, p.online, p.reviewed_by, p.reviewed_at, p.reason = (PartnerStatus.SUSPENDED, False, admin.id,
                                                                       _now(), reason[:255])
        record(self.db, action="p2p.partner_suspended", actor_id=admin.id, entity_type="partner", entity_id=p.id,
               details={"reason": reason[:255]})
        self.db.commit()
        return p

    def list_profiles(self, status: PartnerStatus | None = None) -> list[PartnerProfile]:
        stmt = select(PartnerProfile).order_by(PartnerProfile.created_at.desc())
        if status:
            stmt = stmt.where(PartnerProfile.status == status)
        return list(self.db.scalars(stmt))

    # ---- parceiro ----
    def active_profile(self, user: User) -> PartnerProfile:
        p = profile_of(self.db, user.id)
        if p is None or p.status != PartnerStatus.ACTIVE:
            raise UnprocessableError("Não é um parceiro ativo.", code="NOT_ACTIVE_PARTNER")
        return p

    def set_online(self, user: User, online: bool) -> PartnerProfile:
        p = self.active_profile(user)
        if online:
            have = available_usdc(self.db, self.settings, user.id)
            if have < self.settings.p2p_partner_min_balance_usdc:
                raise UnprocessableError("Saldo abaixo do mínimo exigido para receber pedidos.",
                                         code="PARTNER_MIN_BALANCE")
            p.last_seen_at = _now()
        p.online = online
        self.db.commit()
        return p

    def heartbeat(self, user: User) -> None:
        p = self.active_profile(user)
        p.last_seen_at = _now()
        self.db.commit()

    def add_method(self, user: User, method_id: uuid.UUID, details: dict, min_local: Decimal,
                   max_local: Decimal) -> PartnerMethod:
        p = profile_of(self.db, user.id)
        if p is None or p.status in (PartnerStatus.REJECTED,):
            raise UnprocessableError("Candidate-se como parceiro primeiro.", code="NOT_PARTNER")
        m = self.db.get(PaymentMethod, method_id)
        if m is None or not m.active:
            raise NotFoundError("Método de pagamento não encontrado.")
        if not details or min_local <= 0 or max_local < min_local:
            raise UnprocessableError("Dados ou limites inválidos.", code="INVALID_METHOD_DATA")
        pm = self.db.scalar(select(PartnerMethod).where(PartnerMethod.partner_id == p.id,
                                                        PartnerMethod.method_id == method_id))
        if pm is None:
            pm = PartnerMethod(partner_id=p.id, method_id=method_id, details=details, min_local=q(min_local),
                               max_local=q(max_local))
            self.db.add(pm)
        else:
            pm.details, pm.min_local, pm.max_local, pm.active = details, q(min_local), q(max_local), True
        self.db.commit()
        return pm

    def methods_of(self, profile_id: uuid.UUID) -> list[PartnerMethod]:
        return list(self.db.scalars(select(PartnerMethod).where(PartnerMethod.partner_id == profile_id)))
