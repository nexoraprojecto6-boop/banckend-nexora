"""Seed idempotente do módulo P2P (conta de taxas da plataforma por moeda)."""
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.p2p.orders import P2POrderService


def seed_p2p(db: Session, settings: Settings) -> None:
    svc = P2POrderService(db, settings)
    for ccy in settings.supported_currencies:
        svc.platform_account(ccy)
