"""Ordens P2P em USDC: matching automático, escrow no ledger, confirmação e disputas.

BUY_USDC  (depósito):    o utilizador paga moeda local ao parceiro e recebe USDC.
                         O parceiro aceita primeiro => o seu USDC fica retido (reservado) até concluir.
SELL_USDC (levantamento): o utilizador vende USDC (retido ao criar) e o parceiro paga moeda local.
A taxa (fee) é cobrada sobre o USDC; parte vai para o parceiro (comissão) e o resto para a plataforma.
"""
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.constants import IdentityStatus, LedgerAccountKind, LedgerAccountType, LedgerTxType
from app.core.constants_p2p import (DisputeResolution, DisputeStatus, P2POrderStatus, P2POrderType,
                                    PartnerStatus)
from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.core.money import q
from app.finance.ledger.service import LedgerService, credit, debit
from app.models.finance import LedgerAccount
from app.models.p2p import (P2PDispute, P2POrder, P2POrderOffer, P2PProof, PartnerMethod, PartnerProfile,
                            PaymentMethod)
from app.models.system import Notification
from app.models.user import User
from app.onboarding.phone import phone_ok
from app.p2p.common import available_usdc, ensure_wallet, profile_of, wallet_of
from app.p2p.fx import FxService

AVAILABLE, RESERVED = LedgerAccountKind.WALLET_AVAILABLE, LedgerAccountKind.WALLET_RESERVED
S = P2POrderStatus


def _now() -> datetime:
    return datetime.now(timezone.utc)


class P2POrderService:
    def __init__(self, db: Session, settings: Settings):
        self.db, self.settings = db, settings
        self.ledger = LedgerService(db)
        self.fx = FxService(db, settings)

    @property
    def ccy(self) -> str:
        return self.settings.default_currency

    # ------------------------------------------------------------------ contas e escrow
    def platform_account(self, currency: str) -> LedgerAccount:
        code = f"system:platform_fees:{currency}"
        acc = self.db.scalar(select(LedgerAccount).where(LedgerAccount.code == code))
        if acc:
            return acc
        acc = LedgerAccount(code=code, type=LedgerAccountType.LIABILITY, kind=LedgerAccountKind.PLATFORM_FEES,
                            currency=currency)
        try:
            with self.db.begin_nested():
                self.db.add(acc)
        except IntegrityError:  # criada em paralelo
            acc = self.db.scalar(select(LedgerAccount).where(LedgerAccount.code == code))
        return acc

    def _hold(self, wallet_id: uuid.UUID, amount: Decimal, reference: str) -> None:
        self.ledger.lock_wallets([wallet_id])
        acc = self.ledger.wallet_accounts(wallet_id)
        if self.ledger.account_balance(acc[AVAILABLE]) < amount:
            raise UnprocessableError("Saldo USDC insuficiente.", code="INSUFFICIENT_FUNDS")
        self.ledger.post(reference=reference, tx_type=LedgerTxType.P2P_ESCROW_HOLD, currency=self.ccy,
                         entries=[debit(acc[AVAILABLE], amount), credit(acc[RESERVED], amount)],
                         description="Reserva P2P")

    def _holder_wallet_id(self, order: P2POrder) -> uuid.UUID | None:
        """Carteira com USDC retido (None se ainda não há retenção)."""
        if order.type == P2POrderType.SELL_USDC:
            return order.wallet_id
        if order.partner_id is None:
            return None
        partner = self.db.get(PartnerProfile, order.partner_id)
        w = wallet_of(self.db, partner.user_id, self.ccy)
        return w.id if w else None

    def _release(self, order: P2POrder) -> None:
        wid = self._holder_wallet_id(order)
        if wid is None:
            return
        self.ledger.lock_wallets([wid])
        acc = self.ledger.wallet_accounts(wid)
        self.ledger.post(reference=f"p2p:{order.id}:release", tx_type=LedgerTxType.P2P_ESCROW_RELEASE,
                         currency=self.ccy, entries=[debit(acc[RESERVED], order.usdc_amount),
                                                     credit(acc[AVAILABLE], order.usdc_amount)],
                         description="Libertação de reserva P2P")

    def _settle(self, order: P2POrder) -> None:
        if order.partner_id is None:
            raise UnprocessableError("Ordem sem parceiro.", code="P2P_NO_PARTNER")
        partner = self.db.get(PartnerProfile, order.partner_id)
        pw = wallet_of(self.db, partner.user_id, self.ccy)
        if pw is None:
            raise UnprocessableError("Carteira do parceiro inexistente.", code="P2P_NO_PARTNER_WALLET")
        self.ledger.lock_wallets([order.wallet_id, pw.id])
        ua, pa = self.ledger.wallet_accounts(order.wallet_id), self.ledger.wallet_accounts(pw.id)
        usdc, fee, pc = order.usdc_amount, order.fee_usdc, order.partner_commission_usdc
        if order.type == P2POrderType.BUY_USDC:
            entries = [debit(pa[RESERVED], usdc), credit(ua[AVAILABLE], usdc - fee)]
            if pc > 0:
                entries.append(credit(pa[AVAILABLE], pc))
        else:
            entries = [debit(ua[RESERVED], usdc), credit(pa[AVAILABLE], usdc - fee + pc)]
        if fee - pc > 0:
            entries.append(credit(self.platform_account(self.ccy), fee - pc))
        self.ledger.post(reference=f"p2p:{order.id}:settle", tx_type=LedgerTxType.P2P_SETTLEMENT,
                         currency=self.ccy, entries=entries, description=f"P2P {order.reference}")
        order.status, order.completed_at = S.COMPLETED, _now()

    # ------------------------------------------------------------------ elegibilidade / matching
    def _daily_used(self, partner_id: uuid.UUID) -> Decimal:
        v = self.db.scalar(select(func.coalesce(func.sum(P2POrder.usdc_amount), 0)).where(
            P2POrder.partner_id == partner_id, P2POrder.assigned_at >= _now() - timedelta(hours=24),
            P2POrder.status.in_([S.ASSIGNED, S.PAID, S.COMPLETED, S.DISPUTED])))
        return Decimal(str(v))

    def _eligible(self, order: P2POrder) -> list[PartnerProfile]:
        window = _now() - timedelta(minutes=self.settings.p2p_partner_online_window_minutes)
        stmt = (select(PartnerProfile).join(PartnerMethod, PartnerMethod.partner_id == PartnerProfile.id)
                .where(PartnerProfile.status == PartnerStatus.ACTIVE, PartnerProfile.online.is_(True),
                       PartnerProfile.last_seen_at >= window, PartnerProfile.user_id != order.user_id,
                       PartnerProfile.per_order_max_usdc >= order.usdc_amount,
                       PartnerMethod.method_id == order.method_id, PartnerMethod.active.is_(True),
                       PartnerMethod.min_local <= order.local_amount, PartnerMethod.max_local >= order.local_amount)
                .distinct())
        out = []
        for p in self.db.scalars(stmt):
            if self._daily_used(p.id) + order.usdc_amount > p.daily_limit_usdc:
                continue
            if order.type == P2POrderType.BUY_USDC and available_usdc(
                    self.db, self.settings, p.user_id) < order.usdc_amount:
                continue  # o parceiro tem de ter USDC livre acima do valor pedido
            out.append(p)
        return out

    def _notify(self, user_id: uuid.UUID, kind: str, subject: str) -> None:
        self.db.add(Notification(user_id=user_id, kind=kind, subject=subject[:255]))

    # ------------------------------------------------------------------ criação
    def create_order(self, user: User, *, order_type: P2POrderType, usdc_amount: Decimal, currency: str,
                     method_id: uuid.UUID, idempotency_key: str, receive_details: dict | None = None,
                     payer_details: dict | None = None, ip: str | None = None) -> P2POrder:
        s, currency = self.settings, currency.upper()
        if s.p2p_require_identity and user.identity_status != IdentityStatus.VERIFIED:
            raise UnprocessableError("Verifique a identidade para usar o P2P.", code="IDENTITY_REQUIRED")
        existing = self.db.scalar(select(P2POrder).where(P2POrder.user_id == user.id,
                                                         P2POrder.idempotency_key == idempotency_key))
        if existing:
            return existing
        if user.onboarding_completed_at is None:
            raise UnprocessableError("Complete o registo antes de operar.", code="ONBOARDING_REQUIRED")
        if s.p2p_require_phone and not phone_ok(user, s):
            raise UnprocessableError("Verifique o telefone antes do primeiro depósito.",
                                     code="PHONE_VERIFICATION_REQUIRED")
        usdc_amount = q(usdc_amount)
        if not (s.p2p_min_order_usdc <= usdc_amount <= s.p2p_max_order_usdc):
            raise UnprocessableError(f"Valor fora dos limites ({s.p2p_min_order_usdc} a {s.p2p_max_order_usdc} USDC).",
                                     code="P2P_AMOUNT_LIMITS")
        method = self.db.get(PaymentMethod, method_id)
        if method is None or not method.active or method.currency != currency:
            raise UnprocessableError("Método de pagamento inválido para esta moeda.", code="P2P_INVALID_METHOD")
        if order_type == P2POrderType.SELL_USDC and not receive_details:
            raise UnprocessableError("Indique os dados onde quer receber.", code="P2P_RECEIVE_DETAILS_REQUIRED")
        side = "BUY" if order_type == P2POrderType.BUY_USDC else "SELL"
        rate, local = self.fx.quote(currency, usdc_amount, side)
        fee = q(usdc_amount * Decimal(s.p2p_fee_bps) / Decimal(10000))
        pc = q(fee * Decimal(s.p2p_partner_share_pct) / Decimal(100))
        if fee >= usdc_amount:
            raise UnprocessableError("Taxa inválida para este valor.", code="P2P_FEE_INVALID")
        wallet = ensure_wallet(self.db, s, user)
        order = P2POrder(reference="P2P-" + uuid.uuid4().hex[:12].upper(), idempotency_key=idempotency_key,
                         type=order_type, status=S.OPEN, user_id=user.id, wallet_id=wallet.id, method_id=method_id,
                         usdc_amount=usdc_amount, currency=currency, local_amount=local, rate=rate, fee_usdc=fee,
                         partner_commission_usdc=pc,
                         payment_details=receive_details if order_type == P2POrderType.SELL_USDC else None,
                         payer_details=payer_details if order_type == P2POrderType.BUY_USDC else None,
                         expires_at=_now() + timedelta(minutes=s.p2p_offer_ttl_minutes))
        try:
            self.db.add(order)
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            return self.db.scalar(select(P2POrder).where(P2POrder.user_id == user.id,
                                                         P2POrder.idempotency_key == idempotency_key))
        try:
            if order_type == P2POrderType.SELL_USDC:
                self._hold(wallet.id, usdc_amount, f"p2p:{order.id}:hold")
            for p in self._eligible(order):
                self.db.add(P2POrderOffer(order_id=order.id, partner_id=p.id))
                self._notify(p.user_id, "P2P_REQUEST",
                             f"Novo pedido P2P: {usdc_amount} USDC ({currency} {local}, {method.name})")
            record(self.db, action="p2p.order_created", actor_id=user.id, entity_type="p2p_order",
                   entity_id=order.id, ip=ip, details={"type": order_type.value, "usdc": str(usdc_amount)})
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return order

    def offer_count(self, order_id: uuid.UUID) -> int:
        return self.db.scalar(select(func.count()).select_from(P2POrderOffer).where(
            P2POrderOffer.order_id == order_id)) or 0

    # ------------------------------------------------------------------ aceitação (primeiro ganha)
    def accept(self, partner_user: User, order_id: uuid.UUID, ip: str | None = None) -> P2POrder:
        profile = profile_of(self.db, partner_user.id)
        if profile is None or profile.status != PartnerStatus.ACTIVE:
            raise UnprocessableError("Não é um parceiro ativo.", code="NOT_ACTIVE_PARTNER")
        if not self.db.scalar(select(P2POrderOffer).where(P2POrderOffer.order_id == order_id,
                                                          P2POrderOffer.partner_id == profile.id)):
            raise NotFoundError("Pedido não encontrado.")
        order = self.db.get(P2POrder, order_id)
        if order is None:
            raise NotFoundError("Pedido não encontrado.")
        if self._daily_used(profile.id) + order.usdc_amount > profile.daily_limit_usdc:
            raise UnprocessableError("Limite diário excedido.", code="PARTNER_DAILY_LIMIT")
        now = _now()
        try:
            res = self.db.execute(update(P2POrder).where(P2POrder.id == order_id, P2POrder.status == S.OPEN,
                                                         P2POrder.expires_at > now)
                                  .values(status=S.ASSIGNED, partner_id=profile.id, assigned_at=now,
                                          pay_deadline_at=now + timedelta(minutes=self.settings.p2p_pay_deadline_minutes)))
            if res.rowcount != 1:  # outro parceiro foi mais rápido (ou expirou)
                raise ConflictError("Pedido já atribuído ou expirado.", code="P2P_ORDER_TAKEN")
            self.db.refresh(order)
            if order.type == P2POrderType.BUY_USDC:
                pw = wallet_of(self.db, partner_user.id, self.ccy)
                if pw is None:
                    raise UnprocessableError("Sem carteira USDC.", code="INSUFFICIENT_FUNDS")
                self._hold(pw.id, order.usdc_amount, f"p2p:{order.id}:hold")
                pm = self.db.scalar(select(PartnerMethod).where(PartnerMethod.partner_id == profile.id,
                                                                PartnerMethod.method_id == order.method_id))
                order.payment_details = pm.details if pm else None
            self._notify(order.user_id, "P2P_ACCEPTED", f"Pedido {order.reference} aceite por um parceiro.")
            record(self.db, action="p2p.order_accepted", actor_id=partner_user.id, entity_type="p2p_order",
                   entity_id=order.id, ip=ip)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return order

    # ------------------------------------------------------------------ fluxo
    def party(self, user: User, order_id: uuid.UUID) -> tuple[P2POrder, str]:
        order = self.db.get(P2POrder, order_id)
        if order is None:
            raise NotFoundError("Ordem não encontrada.")
        if order.user_id == user.id:
            return order, "user"
        profile = profile_of(self.db, user.id)
        if profile and order.partner_id == profile.id:
            return order, "partner"
        raise NotFoundError("Ordem não encontrada.")  # 404 (não 403): evita enumeração

    def _partner_user_id(self, order: P2POrder) -> uuid.UUID:
        return self.db.get(PartnerProfile, order.partner_id).user_id

    def mark_paid(self, user: User, order_id: uuid.UUID, proof: str | None, ip: str | None = None) -> P2POrder:
        order, role = self.party(user, order_id)
        payer = "user" if order.type == P2POrderType.BUY_USDC else "partner"
        if role != payer:
            raise UnprocessableError("Só quem paga em moeda local pode marcar como pago.", code="P2P_NOT_PAYER")
        if order.status != S.ASSIGNED:
            raise UnprocessableError("Estado inválido para esta ação.", code="P2P_INVALID_STATE")
        if self.settings.p2p_require_proof and not self.db.scalar(
                select(func.count()).select_from(P2PProof).where(P2PProof.order_id == order.id,
                                                                 P2PProof.uploader_id == user.id)):
            raise UnprocessableError("Envie o comprovativo do pagamento antes de marcar como pago.",
                                     code="PROOF_REQUIRED")
        order.status, order.paid_at, order.proof_reference = S.PAID, _now(), (proof or None)
        other = self._partner_user_id(order) if role == "user" else order.user_id
        self._notify(other, "P2P_PAID", f"Pedido {order.reference}: pagamento marcado. Confirme a receção.")
        record(self.db, action="p2p.order_paid", actor_id=user.id, entity_type="p2p_order", entity_id=order.id, ip=ip)
        self.db.commit()
        return order

    def confirm(self, user: User, order_id: uuid.UUID, ip: str | None = None) -> P2POrder:
        order, role = self.party(user, order_id)
        receiver = "partner" if order.type == P2POrderType.BUY_USDC else "user"
        if role != receiver:
            raise UnprocessableError("Só quem recebe a moeda local pode confirmar.", code="P2P_NOT_RECEIVER")
        if order.status != S.PAID:
            raise UnprocessableError("Estado inválido para esta ação.", code="P2P_INVALID_STATE")
        try:
            self._settle(order)
            record(self.db, action="p2p.order_completed", actor_id=user.id, entity_type="p2p_order",
                   entity_id=order.id, ip=ip)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return order

    def cancel(self, user: User, order_id: uuid.UUID, reason: str | None = None, ip: str | None = None) -> P2POrder:
        order, role = self.party(user, order_id)
        if role != "user":
            raise UnprocessableError("Só quem criou a ordem a pode cancelar.", code="P2P_NOT_OWNER")
        if order.status not in (S.OPEN, S.ASSIGNED):
            raise UnprocessableError("Já não pode cancelar; abra uma disputa se necessário.", code="P2P_INVALID_STATE")
        try:
            self._release(order)
            order.status, order.cancel_reason = S.CANCELLED, (reason or "Cancelada pelo utilizador")[:255]
            record(self.db, action="p2p.order_cancelled", actor_id=user.id, entity_type="p2p_order",
                   entity_id=order.id, ip=ip)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return order

    def expire_orders(self) -> int:
        """Expira ordens sem aceitação e ordens aceites sem pagamento a tempo. Chamar periodicamente."""
        now, n = _now(), 0
        rows = list(self.db.scalars(select(P2POrder).where(
            ((P2POrder.status == S.OPEN) & (P2POrder.expires_at < now)) |
            ((P2POrder.status == S.ASSIGNED) & (P2POrder.pay_deadline_at < now)))))
        for o in rows:
            self._release(o)
            if o.status == S.OPEN:
                o.status, o.cancel_reason = S.EXPIRED, "Nenhum parceiro aceitou a tempo"
            else:
                o.status, o.cancel_reason = S.CANCELLED, "Prazo de pagamento excedido"
            self._notify(o.user_id, "P2P_EXPIRED", f"Pedido {o.reference} terminou: {o.cancel_reason}.")
            n += 1
        self.db.commit()
        return n

    # ------------------------------------------------------------------ disputas
    def open_dispute(self, user: User, order_id: uuid.UUID, reason: str) -> P2PDispute:
        order, _ = self.party(user, order_id)
        if order.status not in (S.ASSIGNED, S.PAID):
            raise UnprocessableError("Só é possível disputar ordens aceites ou pagas.", code="P2P_INVALID_STATE")
        order.status = S.DISPUTED
        d = P2PDispute(order_id=order.id, opened_by=user.id, reason=reason[:2000])
        self.db.add(d)
        self.db.flush()
        record(self.db, action="p2p.dispute_opened", actor_id=user.id, entity_type="p2p_order", entity_id=order.id)
        self.db.commit()
        return d

    def list_disputes(self, status: DisputeStatus | None = DisputeStatus.OPEN) -> list[P2PDispute]:
        stmt = select(P2PDispute).order_by(P2PDispute.created_at)
        if status:
            stmt = stmt.where(P2PDispute.status == status)
        return list(self.db.scalars(stmt))

    def resolve_dispute(self, admin: User, dispute_id: uuid.UUID, resolution: DisputeResolution,
                        note: str | None = None) -> P2PDispute:
        d = self.db.get(P2PDispute, dispute_id)
        if d is None:
            raise NotFoundError("Disputa não encontrada.")
        if d.status != DisputeStatus.OPEN:
            raise ConflictError("Disputa já resolvida.", code="DISPUTE_RESOLVED")
        order = self.db.get(P2POrder, d.order_id)
        try:
            if resolution == DisputeResolution.RELEASE:
                self._settle(order)
            else:
                self._release(order)
                order.status, order.cancel_reason = S.CANCELLED, "Disputa resolvida: reembolso"
            d.status, d.resolution, d.resolved_by, d.resolved_at = (DisputeStatus.RESOLVED, resolution, admin.id,
                                                                    _now())
            d.resolution_note = note
            self._notify(order.user_id, "P2P_DISPUTE_RESOLVED", f"Disputa do pedido {order.reference} resolvida.")
            if order.partner_id:
                self._notify(self._partner_user_id(order), "P2P_DISPUTE_RESOLVED",
                             f"Disputa do pedido {order.reference} resolvida.")
            record(self.db, action="p2p.dispute_resolved", actor_id=admin.id, entity_type="p2p_order",
                   entity_id=order.id, details={"resolution": resolution.value})
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return d

    # ------------------------------------------------------------------ consultas
    def my_orders(self, user: User, limit: int = 50) -> list[P2POrder]:
        return list(self.db.scalars(select(P2POrder).where(P2POrder.user_id == user.id)
                                    .order_by(P2POrder.created_at.desc()).limit(limit)))

    def partner_orders(self, user: User, limit: int = 50) -> list[P2POrder]:
        p = profile_of(self.db, user.id)
        if p is None:
            return []
        return list(self.db.scalars(select(P2POrder).where(P2POrder.partner_id == p.id)
                                    .order_by(P2POrder.created_at.desc()).limit(limit)))

    def partner_requests(self, user: User) -> list[P2POrder]:
        p = profile_of(self.db, user.id)
        if p is None:
            return []
        return list(self.db.scalars(
            select(P2POrder).join(P2POrderOffer, P2POrderOffer.order_id == P2POrder.id)
            .where(P2POrderOffer.partner_id == p.id, P2POrder.status == S.OPEN, P2POrder.expires_at > _now())
            .order_by(P2POrder.created_at.desc())))
