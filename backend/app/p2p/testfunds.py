"""Crédito de USDC de TESTE (não é dinheiro real). Só com TEST_FEATURES_ENABLED=true e fora de produção.
Contrapartida contabilística: conta de compensação do sistema (como um depósito simulado). Auditado e com limites."""
import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.constants import EntryDirection, LedgerAccountKind, LedgerTxType
from app.core.exceptions import NotFoundError, UnprocessableError
from app.core.money import q
from app.finance.ledger.service import LedgerService, credit, debit
from app.models.finance import LedgerEntry, LedgerTransaction
from app.models.user import User
from app.p2p.common import ensure_wallet


def enabled(settings: Settings) -> bool:
    return settings.test_features_enabled and settings.environment not in {"production", "staging"}


def credit_test(db: Session, settings: Settings, admin: User, email: str, amount: Decimal, ip: str | None = None) -> dict:
    if not enabled(settings):
        raise UnprocessableError("Funcionalidades de teste desativadas.", code="TEST_FEATURES_DISABLED")
    amount = q(amount)
    if amount <= 0 or amount > settings.test_credit_max_usdc:
        raise UnprocessableError(f"Valor entre 0 e {settings.test_credit_max_usdc} USDC.", code="TEST_AMOUNT")
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        raise NotFoundError("Utilizador não encontrado.")
    ledger, ccy = LedgerService(db), settings.default_currency
    wallet = ensure_wallet(db, settings, user)
    avail = ledger.wallet_accounts(wallet.id)[LedgerAccountKind.WALLET_AVAILABLE]
    prefix = f"testcredit:{user.id}:"
    given = db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount), 0))
                      .join(LedgerTransaction, LedgerTransaction.id == LedgerEntry.transaction_id)
                      .where(LedgerTransaction.reference.like(prefix + "%"), LedgerEntry.account_id == avail.id,
                          LedgerEntry.direction == EntryDirection.CREDIT))
    if Decimal(str(given)) + amount > settings.test_credit_user_cap_usdc:
        raise UnprocessableError(f"Limite de crédito de teste por utilizador: {settings.test_credit_user_cap_usdc} USDC.",
                                 code="TEST_CAP")
    ledger.lock_wallets([wallet.id])
    ledger.post(reference=prefix + uuid.uuid4().hex[:8], tx_type=LedgerTxType.P2P_SETTLEMENT, currency=ccy,
                entries=[debit(ledger.system_account(ccy), amount), credit(avail, amount)],
                description="CRÉDITO DE TESTE (não é dinheiro real)")
    record(db, action="test.credit", actor_id=admin.id, entity_type="user", entity_id=user.id, ip=ip,
           details={"usdc": str(amount), "email": user.email})
    db.commit()
    return {"email": user.email, "credited": str(amount), "currency": ccy}
