"""Reconciliação do P2P (complementa a existente, que não conhece o USDC retido em ordens P2P).

Verifica: (1) saldo reservado de cada carteira = ordens P2P abertas + saldos congelados; (2) ordens concluídas têm
lançamento de liquidação e as canceladas/expiradas têm libertação; (3) conta de taxas = taxas das ordens concluídas;
(4) razão equilibrado. Os desvios exigem intervenção do administrador (ver release_orphan, auditada)."""
import uuid
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.constants import EntryDirection
from app.core.constants_p2p import P2POrderStatus as S, P2POrderType
from app.core.exceptions import NotFoundError, UnprocessableError
from app.core.money import q
from app.finance.ledger.service import credit, debit
from app.models.finance import LedgerAccount, LedgerEntry, LedgerTransaction, Wallet
from app.models.p2p import P2POrder, PartnerProfile
from app.models.user import User
from app.core.constants import LedgerTxType, LedgerAccountKind
from app.p2p.orders import AVAILABLE, RESERVED, P2POrderService

OPEN_HOLD = {S.OPEN, S.ASSIGNED, S.PAID, S.DISPUTED}


def expected_reserved(db: Session, ccy: str) -> dict[uuid.UUID, Decimal]:
    exp: dict[uuid.UUID, Decimal] = defaultdict(Decimal)
    for o in db.scalars(select(P2POrder).where(P2POrder.status.in_(OPEN_HOLD))):
        if o.type == P2POrderType.SELL_USDC:
            exp[o.wallet_id] += Decimal(str(o.usdc_amount))
        elif o.partner_id is not None and o.status != S.OPEN:
            p = db.get(PartnerProfile, o.partner_id)
            w = db.scalar(select(Wallet).where(Wallet.user_id == p.user_id, Wallet.currency == ccy))
            if w:
                exp[w.id] += Decimal(str(o.usdc_amount))
    for p in db.scalars(select(PartnerProfile).where(PartnerProfile.frozen_at.is_not(None))):
        w = db.scalar(select(Wallet).where(Wallet.user_id == p.user_id, Wallet.currency == ccy))
        if w:
            exp[w.id] += Decimal(str(p.frozen_amount))
    return exp


def actual_reserved(db: Session, ccy: str) -> dict[uuid.UUID, tuple[LedgerAccount, Decimal]]:
    signed = case((LedgerEntry.direction == EntryDirection.CREDIT, LedgerEntry.amount), else_=-LedgerEntry.amount)
    rows = db.execute(
        select(LedgerAccount, func.coalesce(func.sum(signed), 0)).outerjoin(LedgerEntry, LedgerEntry.account_id == LedgerAccount.id)
        .where(LedgerAccount.kind == RESERVED, LedgerAccount.currency == ccy).group_by(LedgerAccount.id)).all()
    return {acc.wallet_id: (acc, q(Decimal(str(total)))) for acc, total in rows if acc.wallet_id}


def run(db: Session, settings: Settings, actor: User | None = None) -> dict:
    ccy = settings.default_currency
    issues: list[dict] = []
    exp, act = expected_reserved(db, ccy), actual_reserved(db, ccy)
    for wid in set(exp) | set(act):
        e, a = q(exp.get(wid, Decimal("0"))), act.get(wid, (None, Decimal("0")))[1]
        if e != a:
            w = db.get(Wallet, wid)
            u = db.get(User, w.user_id) if w else None
            issues.append({"kind": "MISSING_RESERVE" if a < e else "EXCESS_RESERVE", "wallet_id": str(wid),
                           "user": u.email if u else None, "expected": str(e), "actual": str(a), "diff": str(a - e)})
    # ordens concluídas/canceladas com lançamento em falta
    orders = list(db.scalars(select(P2POrder).where(P2POrder.status.in_([S.COMPLETED, S.CANCELLED, S.EXPIRED]))))
    refs: dict[str, tuple[P2POrder, str]] = {}
    for o in orders:
        if o.status == S.COMPLETED:
            refs[f"p2p:{o.id}:settle"] = (o, "SETTLE_MISSING")
        elif o.type == P2POrderType.SELL_USDC or o.partner_id is not None:
            refs[f"p2p:{o.id}:release"] = (o, "RELEASE_MISSING")
    found = set()
    keys = list(refs)
    for i in range(0, len(keys), 500):
        found |= set(db.scalars(select(LedgerTransaction.reference).where(LedgerTransaction.reference.in_(keys[i:i + 500]))))
    for ref, (o, kind) in refs.items():
        if ref not in found:
            issues.append({"kind": kind, "order": o.reference, "order_id": str(o.id), "status": o.status.value})
    # conta de taxas
    plat = db.scalar(select(LedgerAccount).where(LedgerAccount.code == f"system:platform_fees:{ccy}"))
    exp_fees = q(sum((Decimal(str(o.fee_usdc)) - Decimal(str(o.partner_commission_usdc)) for o in orders
                      if o.status == S.COMPLETED), Decimal("0")))
    if plat is not None:
        signed = case((LedgerEntry.direction == EntryDirection.CREDIT, LedgerEntry.amount), else_=-LedgerEntry.amount)
        bal = q(Decimal(str(db.scalar(select(func.coalesce(func.sum(signed), 0)).where(LedgerEntry.account_id == plat.id)))))
        if bal != exp_fees:
            issues.append({"kind": "FEES_MISMATCH", "expected": str(exp_fees), "actual": str(bal)})
    # razão equilibrado
    d = db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount), 0)).join(LedgerTransaction, LedgerTransaction.id == LedgerEntry.transaction_id)
                  .where(LedgerTransaction.currency == ccy, LedgerEntry.direction == EntryDirection.DEBIT))
    c = db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount), 0)).join(LedgerTransaction, LedgerTransaction.id == LedgerEntry.transaction_id)
                  .where(LedgerTransaction.currency == ccy, LedgerEntry.direction == EntryDirection.CREDIT))
    if Decimal(str(d)) != Decimal(str(c)):
        issues.append({"kind": "LEDGER_UNBALANCED", "debits": str(d), "credits": str(c)})
    result = {"ok": not issues, "checked": {"wallets_with_reserve": len(set(exp) | set(act)), "closed_orders": len(orders)},
              "discrepancies": issues}
    record(db, action="p2p.reconciliation_run", actor_id=actor.id if actor else None,
           details={"ok": result["ok"], "issues": len(issues)})
    db.commit()
    return result


def release_orphan(db: Session, settings: Settings, admin: User, wallet_id: uuid.UUID, amount: Decimal, reason: str,
                   ip: str | None = None) -> dict:
    """Intervenção do admin: liberta reserva em excesso (sem ordem/congelamento que a justifique). Auditada."""
    reason = (reason or "").strip()
    if len(reason) < 10:
        raise UnprocessableError("Indique o motivo (mínimo 10 caracteres).", code="REASON_REQUIRED")
    ccy = settings.default_currency
    acc_pair = actual_reserved(db, ccy).get(wallet_id)
    if acc_pair is None:
        raise NotFoundError("Carteira sem conta reservada.")
    excess = acc_pair[1] - q(expected_reserved(db, ccy).get(wallet_id, Decimal("0")))
    amount = q(amount)
    if amount <= 0 or amount > excess:
        raise UnprocessableError(f"Só pode libertar até ao excesso apurado ({excess} USDC).", code="NOT_ORPHAN")
    svc = P2POrderService(db, settings)
    svc.ledger.lock_wallets([wallet_id])
    acc = svc.ledger.wallet_accounts(wallet_id)
    svc.ledger.post(reference=f"p2p:orphan:{wallet_id}:{uuid.uuid4().hex[:8]}", tx_type=LedgerTxType.P2P_ESCROW_RELEASE,
                    currency=ccy, entries=[debit(acc[RESERVED], amount), credit(acc[AVAILABLE], amount)],
                    description="Libertação de reserva órfã (intervenção do administrador)")
    record(db, action="p2p.orphan_released", actor_id=admin.id, entity_type="wallet", entity_id=wallet_id, ip=ip,
           details={"amount": str(amount), "reason": reason[:500]})
    db.commit()
    return {"released": str(amount), "wallet_id": str(wallet_id)}
