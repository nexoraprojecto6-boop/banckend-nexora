"""Congelamento automático do parceiro e libertação auditada.

Regra: num depósito (BUY_USDC), se o utilizador marcou "paguei" (com comprovativo) e o parceiro não confirma dentro do
prazo, o saldo TOTAL disponível do parceiro é congelado de imediato e a ordem passa a disputa automática.
Só um administrador liberta (com motivo e registo de auditoria), depois de resolvidas as disputas abertas."""
import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.audit.service import record
from app.core.constants import LedgerTxType
from app.core.constants_p2p import DisputeStatus, P2POrderStatus, P2POrderType, PartnerStatus
from app.core.exceptions import NotFoundError, UnprocessableError
from app.core.money import q
from app.finance.ledger.service import credit, debit
from app.models.p2p import P2PDispute, P2POrder, PartnerProfile
from app.models.user import User
from app.p2p.orders import AVAILABLE, RESERVED, P2POrderService, S, _now
from app.p2p.common import wallet_of


class P2PSafetyService(P2POrderService):
    # ------------------------------------------------------------------ congelar
    def _freeze_partner(self, partner: PartnerProfile, order: P2POrder, reason: str) -> Decimal:
        frozen = Decimal("0")
        w = wallet_of(self.db, partner.user_id, self.ccy)
        if w is not None:
            self.ledger.lock_wallets([w.id])
            acc = self.ledger.wallet_accounts(w.id)
            avail = self.ledger.account_balance(acc[AVAILABLE])
            if avail > 0:
                self.ledger.post(reference=f"p2p:{order.id}:freeze", tx_type=LedgerTxType.P2P_ESCROW_HOLD,
                                 currency=self.ccy, entries=[debit(acc[AVAILABLE], avail), credit(acc[RESERVED], avail)],
                                 description=f"Congelamento automático {order.reference}")
                frozen = avail
        partner.frozen_amount = q(Decimal(str(partner.frozen_amount or 0)) + frozen)
        partner.frozen_at = partner.frozen_at or _now()
        partner.freeze_reason = reason[:255]
        partner.status, partner.online = PartnerStatus.SUSPENDED, False
        return frozen

    def auto_freeze_overdue(self) -> int:
        cutoff = _now() - timedelta(minutes=self.settings.p2p_confirm_deadline_minutes)
        rows = list(self.db.scalars(select(P2POrder).where(
            P2POrder.status == S.PAID, P2POrder.type == P2POrderType.BUY_USDC, P2POrder.paid_at < cutoff)))
        for o in rows:
            partner = self.db.get(PartnerProfile, o.partner_id)
            reason = f"Não confirmou o pagamento da ordem {o.reference} dentro de {self.settings.p2p_confirm_deadline_minutes} min"
            o.status = S.DISPUTED
            self.db.add(P2PDispute(order_id=o.id, opened_by=o.user_id, auto=True,
                                   reason="Disputa automática: o cliente marcou o pagamento com comprovativo e o "
                                          "parceiro não confirmou a tempo. Saldo do parceiro congelado."))
            frozen = self._freeze_partner(partner, o, reason)
            self._notify(partner.user_id, "P2P_FROZEN",
                         f"O seu saldo foi congelado ({frozen} USDC): ordem {o.reference} sem confirmação. "
                         "Só a administração o pode libertar.")
            self._notify(o.user_id, "P2P_AUTO_DISPUTE", f"Ordem {o.reference}: a equipa vai analisar o seu pagamento.")
            record(self.db, action="p2p.auto_freeze", actor_id=None, entity_type="partner", entity_id=partner.id,
                   details={"order": o.reference, "frozen_usdc": str(frozen)})
        self.db.commit()
        return len(rows)

    # ------------------------------------------------------------------ libertar (admin, auditado)
    def unfreeze_partner(self, admin: User, profile_id: uuid.UUID, reason: str, ip: str | None = None) -> PartnerProfile:
        reason = (reason or "").strip()
        if len(reason) < 10:
            raise UnprocessableError("Indique o motivo da libertação (mínimo 10 caracteres).", code="REASON_REQUIRED")
        p = self.db.get(PartnerProfile, profile_id)
        if p is None:
            raise NotFoundError("Parceiro não encontrado.")
        if p.frozen_at is None:
            raise UnprocessableError("O parceiro não tem saldo congelado.", code="NOT_FROZEN")
        open_disputes = self.db.scalar(
            select(func.count()).select_from(P2PDispute).join(P2POrder, P2POrder.id == P2PDispute.order_id)
            .where(P2POrder.partner_id == p.id, P2PDispute.status == DisputeStatus.OPEN)) or 0
        if open_disputes:
            raise UnprocessableError("Resolva primeiro as disputas abertas deste parceiro.", code="OPEN_DISPUTES")
        released = Decimal("0")
        w = wallet_of(self.db, p.user_id, self.ccy)
        if w is not None and Decimal(str(p.frozen_amount)) > 0:
            self.ledger.lock_wallets([w.id])
            acc = self.ledger.wallet_accounts(w.id)
            released = min(Decimal(str(p.frozen_amount)), self.ledger.account_balance(acc[RESERVED]))
            if released > 0:
                self.ledger.post(reference=f"p2p:unfreeze:{p.id}:{uuid.uuid4().hex[:8]}",
                                 tx_type=LedgerTxType.P2P_ESCROW_RELEASE, currency=self.ccy,
                                 entries=[debit(acc[RESERVED], released), credit(acc[AVAILABLE], released)],
                                 description="Libertação auditada de saldo congelado")
        p.frozen_amount, p.frozen_at, p.freeze_reason = Decimal("0"), None, None
        record(self.db, action="p2p.partner_unfrozen", actor_id=admin.id, entity_type="partner", entity_id=p.id, ip=ip,
               details={"reason": reason[:500], "released_usdc": str(released)})
        self._notify(p.user_id, "P2P_UNFROZEN", "O seu saldo foi libertado pela administração.")
        self.db.commit()
        return p
