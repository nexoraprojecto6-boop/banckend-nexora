"""Modelos do câmbio fixo, métodos de pagamento, parceiros P2P e ordens P2P."""
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Index, Integer, JSON, LargeBinary, Numeric, String, Text, UniqueConstraint, Uuid, false
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants_p2p import DisputeResolution, DisputeStatus, P2POrderStatus, P2POrderType, PartnerStatus
from app.database.base import Base
from app.database.types import UTCDateTime
from app.models.finance import CCY, MONEY
from app.models.mixins import CreatedAt, Timestamps, UUIDPk, enum_type

RATE = Numeric(20, 8)


class FxRate(Base, UUIDPk, Timestamps):
    """Câmbio fixo da app: unidades de moeda local por 1 USDC (ex.: AOA = 900)."""
    __tablename__ = "fx_rates"
    currency: Mapped[str] = mapped_column(CCY, unique=True, nullable=False)
    rate: Mapped[Decimal] = mapped_column(RATE, nullable=False)
    spread_bps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # margem da app (100 = 1%)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))


class FxRateHistory(Base, UUIDPk, CreatedAt):
    __tablename__ = "fx_rate_history"
    currency: Mapped[str] = mapped_column(CCY, index=True, nullable=False)
    rate: Mapped[Decimal] = mapped_column(RATE, nullable=False)
    spread_bps: Mapped[int] = mapped_column(Integer, nullable=False)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))


class PaymentMethod(Base, UUIDPk, Timestamps):
    """Catálogo gerido pelo admin (ex.: BAI transferência AO, Unitel Money, PIX...)."""
    __tablename__ = "payment_methods"
    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str] = mapped_column(String(2), nullable=False)
    currency: Mapped[str] = mapped_column(CCY, nullable=False)
    category: Mapped[str] = mapped_column(String(16), default="BANK", server_default="BANK", nullable=False)
    # BANK | MOBILE_WALLET | EWALLET (Binance, Bybit, RedotPay, PIX...) | CRYPTO
    network: Mapped[str | None] = mapped_column(String(32))  # só CRYPTO (TRC-20, Polygon...); país "ZZ" = global
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PartnerProfile(Base, UUIDPk, Timestamps):
    __tablename__ = "partner_profiles"
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), unique=True, nullable=False)
    status: Mapped[PartnerStatus] = mapped_column(enum_type(PartnerStatus), default=PartnerStatus.APPLIED,
                                                  nullable=False)
    online: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    per_order_max_usdc: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    daily_limit_usdc: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    reason: Mapped[str | None] = mapped_column(String(255))
    # congelamento automático (parceiro não confirmou a tempo): só um admin liberta, com auditoria
    frozen_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    frozen_amount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"), server_default="0", nullable=False)
    freeze_reason: Mapped[str | None] = mapped_column(String(255))


class PartnerMethod(Base, UUIDPk, Timestamps):
    """Método/moeda que o parceiro atende, com os dados que o comprador usa para pagar."""
    __tablename__ = "partner_methods"
    __table_args__ = (UniqueConstraint("partner_id", "method_id", name="uq_partner_method"),)
    partner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("partner_profiles.id"), index=True, nullable=False)
    method_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("payment_methods.id"), index=True, nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # TODO: cifrar em produção
    min_local: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    max_local: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class P2POrder(Base, UUIDPk, Timestamps):
    __tablename__ = "p2p_orders"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key", name="uq_p2p_orders_user_idem"),
                      Index("ix_p2p_orders_status_type", "status", "type"))
    reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    type: Mapped[P2POrderType] = mapped_column(enum_type(P2POrderType), nullable=False)
    status: Mapped[P2POrderStatus] = mapped_column(enum_type(P2POrderStatus), default=P2POrderStatus.OPEN,
                                                   nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), index=True, nullable=False)
    wallet_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("wallets.id"), nullable=False)
    partner_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("partner_profiles.id"), index=True)
    method_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("payment_methods.id"), nullable=False)
    usdc_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    currency: Mapped[str] = mapped_column(CCY, nullable=False)          # moeda local
    local_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    rate: Mapped[Decimal] = mapped_column(RATE, nullable=False)         # taxa efetiva usada (com margem)
    fee_usdc: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    partner_commission_usdc: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    payment_details: Mapped[dict | None] = mapped_column(JSON)  # BUY: dados do parceiro; SELL: dados do utilizador
    payer_details: Mapped[dict | None] = mapped_column(JSON)    # BUY: de onde o utilizador vai pagar (para o parceiro reconhecer)
    proof_reference: Mapped[str | None] = mapped_column(String(255))
    cancel_reason: Mapped[str | None] = mapped_column(String(255))
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    assigned_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    pay_deadline_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    paid_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class P2POrderOffer(Base, UUIDPk, CreatedAt):
    """Registo de que o pedido foi enviado a este parceiro (só estes podem aceitar)."""
    __tablename__ = "p2p_order_offers"
    __table_args__ = (UniqueConstraint("order_id", "partner_id", name="uq_p2p_offer"),)
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("p2p_orders.id"), index=True, nullable=False)
    partner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("partner_profiles.id"), index=True, nullable=False)


class P2PDispute(Base, UUIDPk, Timestamps):
    __tablename__ = "p2p_disputes"
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("p2p_orders.id"), index=True, nullable=False)
    opened_by: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[DisputeStatus] = mapped_column(enum_type(DisputeStatus), default=DisputeStatus.OPEN, nullable=False)
    resolution: Mapped[DisputeResolution | None] = mapped_column(enum_type(DisputeResolution))
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    resolution_note: Mapped[str | None] = mapped_column(Text)
    auto: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)


class P2PMessage(Base, UUIDPk, CreatedAt):
    """Conversa da ordem (texto simples). Fica guardada para auditoria e disputas."""
    __tablename__ = "p2p_messages"
    __table_args__ = (Index("ix_p2p_messages_order_created", "order_id", "created_at"),)
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("p2p_orders.id"), nullable=False)
    sender_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)


class P2PProof(Base, UUIDPk, CreatedAt):
    """Comprovativo de pagamento. Guardado na base de dados (o disco do Render grátis é efémero)."""
    __tablename__ = "p2p_proofs"
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("p2p_orders.id"), index=True, nullable=False)
    uploader_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String(200), nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
