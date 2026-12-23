"""Câmbio fixo da app: moedas locais contra USDC (a moeda interna única)."""
import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.exceptions import UnprocessableError
from app.core.money import q
from app.models.p2p import FxRate, FxRateHistory


class FxService:
    def __init__(self, db: Session, settings: Settings):
        self.db, self.settings = db, settings

    @property
    def base(self) -> str:
        return self.settings.default_currency

    def _rate(self, currency: str) -> FxRate:
        r = self.db.scalar(select(FxRate).where(FxRate.currency == currency.upper(), FxRate.active.is_(True)))
        if r is None:
            raise UnprocessableError("Sem taxa de câmbio para esta moeda.", code="FX_RATE_MISSING")
        return r

    def list_rates(self) -> list[FxRate]:
        return list(self.db.scalars(select(FxRate).where(FxRate.active.is_(True)).order_by(FxRate.currency)))

    def quote(self, currency: str, usdc_amount: Decimal, side: str) -> tuple[Decimal, Decimal]:
        """side=BUY: o utilizador compra USDC (paga mais moeda local); SELL: vende (recebe menos).
        Devolve (taxa efetiva, montante em moeda local)."""
        if currency.upper() == self.base:
            return Decimal(1), q(usdc_amount)
        r = self._rate(currency)
        spread = Decimal(r.spread_bps) / Decimal(10000)
        rate = Decimal(str(r.rate))
        eff = rate * (1 + spread) if side == "BUY" else rate * (1 - spread)
        return eff, q(usdc_amount * eff)

    def convert(self, amount: Decimal, src: str, dst: str) -> Decimal:
        """Conversão de visualização (taxa média, sem margem), sempre via USDC."""
        src, dst = src.upper(), dst.upper()
        if src == dst:
            return q(amount)
        usdc = amount if src == self.base else amount / Decimal(str(self._rate(src).rate))
        out = usdc if dst == self.base else usdc * Decimal(str(self._rate(dst).rate))
        return q(out)

    def set_rate(self, admin_id: uuid.UUID, currency: str, rate: Decimal, spread_bps: int, active: bool = True,
                 ip: str | None = None) -> FxRate:
        currency = currency.upper()
        if currency == self.base:
            raise UnprocessableError("USDC é a moeda base e não tem taxa.", code="FX_BASE_CURRENCY")
        if rate <= 0 or not (0 <= spread_bps <= 2000):
            raise UnprocessableError("Taxa ou margem inválida.", code="FX_INVALID")
        row = self.db.scalar(select(FxRate).where(FxRate.currency == currency))
        if row is None:
            row = FxRate(currency=currency, rate=rate, spread_bps=spread_bps, active=active, updated_by=admin_id)
            self.db.add(row)
        else:
            row.rate, row.spread_bps, row.active, row.updated_by = rate, spread_bps, active, admin_id
        self.db.add(FxRateHistory(currency=currency, rate=rate, spread_bps=spread_bps, changed_by=admin_id))
        self.db.flush()
        record(self.db, action="fx.rate_set", actor_id=admin_id, entity_type="fx_rate", entity_id=row.id, ip=ip,
               details={"currency": currency, "rate": str(rate), "spread_bps": spread_bps})
        self.db.commit()
        return row
