"""Auxiliares partilhados: carteira USDC e perfil de parceiro."""
import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.finance.ledger.service import LedgerService
from app.finance.wallets.service import WalletService
from app.models.finance import Wallet
from app.models.p2p import PartnerProfile
from app.models.user import User


def wallet_of(db: Session, user_id: uuid.UUID, currency: str) -> Wallet | None:
    return db.scalar(select(Wallet).where(Wallet.user_id == user_id, Wallet.currency == currency))


def ensure_wallet(db: Session, settings: Settings, user: User) -> Wallet:
    """Carteira única em USDC: cria-se na primeira utilização."""
    wallet = wallet_of(db, user.id, settings.default_currency)
    return wallet or WalletService(db, settings).create_wallet(user, settings.default_currency)


def available_usdc(db: Session, settings: Settings, user_id: uuid.UUID) -> Decimal:
    wallet = wallet_of(db, user_id, settings.default_currency)
    if wallet is None:
        return Decimal("0")
    return LedgerService(db).wallet_balances(wallet.id)[0]


def profile_of(db: Session, user_id: uuid.UUID) -> PartnerProfile | None:
    return db.scalar(select(PartnerProfile).where(PartnerProfile.user_id == user_id))
