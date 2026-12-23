"""API P2P/USDC: carteira, câmbio, ordens, parceiros e administração."""
import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.p2p._deps import get_current_user, get_db, require_perm
from app.core.config import Settings, get_settings
from app.core.exceptions import UnprocessableError
from app.core.constants_p2p import DisputeResolution, P2POrderType, PartnerStatus
from app.core.permissions import Perm
from app.models.p2p import P2POrder
from app.models.user import User
from app.p2p.common import ensure_wallet
from app.p2p.fx import FxService
from app.p2p.orders import P2POrderService
from app.p2p.partners import PartnerService
from app.finance.ledger.service import LedgerService

router = APIRouter(prefix="/p2p", tags=["p2p"])


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _iso(v):
    return v.isoformat() if v else None


def order_dict(o, show_details: bool = False) -> dict:
    d = {"id": str(o.id), "reference": o.reference, "type": o.type.value, "status": o.status.value,
         "usdc_amount": str(o.usdc_amount), "currency": o.currency, "local_amount": str(o.local_amount),
         "rate": str(o.rate), "fee_usdc": str(o.fee_usdc), "method_id": str(o.method_id),
         "partner_assigned": o.partner_id is not None, "proof_reference": o.proof_reference,
         "cancel_reason": o.cancel_reason, "expires_at": _iso(o.expires_at), "pay_deadline_at": _iso(o.pay_deadline_at),
         "created_at": _iso(o.created_at), "completed_at": _iso(o.completed_at)}
    if show_details:
        d["payment_details"] = o.payment_details
        d["payer_details"] = o.payer_details
    return d


def profile_dict(p) -> dict:
    return {"id": str(p.id), "user_id": str(p.user_id), "status": p.status.value, "online": p.online,
            "per_order_max_usdc": str(p.per_order_max_usdc), "daily_limit_usdc": str(p.daily_limit_usdc),
            "reason": p.reason, "last_seen_at": _iso(p.last_seen_at),
            "frozen_at": _iso(p.frozen_at), "frozen_amount": str(p.frozen_amount), "freeze_reason": p.freeze_reason}


# ---------------------------------------------------------------- carteira e câmbio
@router.get("/wallet")
def my_wallet(display: str | None = None, user=Depends(get_current_user), db: Session = Depends(get_db),
              settings: Settings = Depends(get_settings)):
    """Saldo único em USDC. `?display=AOA` mostra também o valor convertido ao câmbio da app."""
    wallet = ensure_wallet(db, settings, user)
    available, reserved = LedgerService(db).wallet_balances(wallet.id)
    out = {"wallet_id": str(wallet.id), "currency": settings.default_currency,
           "available": str(available), "reserved": str(reserved)}
    if display and display.upper() != settings.default_currency:
        fx = FxService(db, settings)
        try:
            out["display"] = {"currency": display.upper(),
                              "available": str(fx.convert(available, settings.default_currency, display)),
                              "reserved": str(fx.convert(reserved, settings.default_currency, display))}
        except UnprocessableError:
            pass  # sem taxa para esta moeda: mostra só o USDC
    return out


@router.get("/fx/rates")
def fx_rates(user=Depends(get_current_user), db: Session = Depends(get_db),
             settings: Settings = Depends(get_settings)):
    return {"base": settings.default_currency,
            "rates": [{"currency": r.currency, "per_usdc": str(r.rate), "spread_bps": r.spread_bps}
                      for r in FxService(db, settings).list_rates()]}


@router.get("/fx/convert")
def fx_convert(amount: Decimal, source: str, target: str, user=Depends(get_current_user),
               db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return {"amount": str(amount), "from": source.upper(), "to": target.upper(),
            "result": str(FxService(db, settings).convert(amount, source, target))}


class RateIn(BaseModel):
    rate: Decimal = Field(gt=0)
    spread_bps: int = Field(default=0, ge=0, le=2000)
    active: bool = True


@router.post("/admin/fx/rates/{currency}")
@router.put("/admin/fx/rates/{currency}")
def admin_set_rate(currency: str, body: RateIn, request: Request, admin=Depends(require_perm(Perm.FX_MANAGE)),
                   db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    r = FxService(db, settings).set_rate(admin.id, currency, body.rate, body.spread_bps, body.active, _ip(request))
    return {"currency": r.currency, "per_usdc": str(r.rate), "spread_bps": r.spread_bps, "active": r.active}


# ---------------------------------------------------------------- métodos de pagamento
@router.get("/payment-methods")
def payment_methods(country: str | None = None, user=Depends(get_current_user), db: Session = Depends(get_db),
                    settings: Settings = Depends(get_settings)):
    return [{"id": str(m.id), "code": m.code, "name": m.name, "country": m.country, "currency": m.currency,
             "category": m.category, "network": m.network}
            for m in PartnerService(db, settings).list_methods(country)]


class MethodIn(BaseModel):
    code: str = Field(min_length=2, max_length=48)
    name: str = Field(min_length=2, max_length=100)
    country: str = Field(min_length=2, max_length=2)
    currency: str = Field(min_length=3, max_length=8)
    category: str = Field(default="BANK", pattern=r"^(BANK|MOBILE_WALLET|EWALLET|CRYPTO)$")
    network: str | None = Field(default=None, max_length=32)


@router.post("/admin/payment-methods", status_code=201)
def admin_create_method(body: MethodIn, admin=Depends(require_perm(Perm.FX_MANAGE)), db: Session = Depends(get_db),
                        settings: Settings = Depends(get_settings)):
    m = PartnerService(db, settings).create_method(admin, body.code, body.name, body.country, body.currency,
                                                   body.category, body.network)
    return {"id": str(m.id), "code": m.code}


class BulkMethodsIn(BaseModel):
    items: list[MethodIn] = Field(min_length=1, max_length=2000)


@router.post("/admin/payment-methods/bulk")
def admin_bulk_methods(body: BulkMethodsIn, admin=Depends(require_perm(Perm.FX_MANAGE)),
                       db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    """Importa um catálogo (ex.: de um CSV convertido). Idempotente por código."""
    return PartnerService(db, settings).import_methods(admin, [i.model_dump() for i in body.items])


@router.post("/admin/catalog/seed")
def admin_seed_catalog(admin=Depends(require_perm(Perm.FX_MANAGE)), db: Session = Depends(get_db),
                       settings: Settings = Depends(get_settings)):
    """Carrega o catálogo inicial (bancos e carteiras de AO, MZ, BR, PT, CV; exchanges; cripto). Idempotente."""
    from app.p2p.catalog import as_dicts
    return PartnerService(db, settings).import_methods(admin, as_dicts())


# ---------------------------------------------------------------- ordens do utilizador
class OrderIn(BaseModel):
    type: P2POrderType
    usdc_amount: Decimal = Field(gt=0, max_digits=20, decimal_places=2)
    currency: str = Field(min_length=3, max_length=8)
    method_id: uuid.UUID
    receive_details: dict | None = None  # obrigatório em SELL_USDC (onde quer receber)
    payer_details: dict | None = None    # BUY_USDC: de onde vai pagar (ajuda o parceiro a reconhecer o pagamento)


@router.post("/orders", status_code=201)
def create_order(body: OrderIn, request: Request, idempotency_key: str = Header(..., alias="Idempotency-Key"),
                 user=Depends(get_current_user), db: Session = Depends(get_db),
                 settings: Settings = Depends(get_settings)):
    svc = P2POrderService(db, settings)
    svc.expire_orders()
    o = svc.create_order(user, order_type=body.type, usdc_amount=body.usdc_amount, currency=body.currency,
                         method_id=body.method_id, idempotency_key=idempotency_key,
                         receive_details=body.receive_details, payer_details=body.payer_details,
                         ip=_ip(request))
    return {**order_dict(o, True), "partners_notified": svc.offer_count(o.id)}


@router.get("/orders")
def my_orders(user=Depends(get_current_user), db: Session = Depends(get_db),
              settings: Settings = Depends(get_settings)):
    return [order_dict(o, o.partner_id is not None) for o in P2POrderService(db, settings).my_orders(user)]


@router.get("/orders/{order_id}")
def get_order(order_id: uuid.UUID, user=Depends(get_current_user), db: Session = Depends(get_db),
              settings: Settings = Depends(get_settings)):
    o, role = P2POrderService(db, settings).party(user, order_id)
    return {**order_dict(o, o.partner_id is not None), "role": role}


class ProofIn(BaseModel):
    proof_reference: str | None = Field(default=None, max_length=255)


@router.post("/orders/{order_id}/paid")
def order_paid(order_id: uuid.UUID, body: ProofIn, request: Request, user=Depends(get_current_user),
               db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return order_dict(P2POrderService(db, settings).mark_paid(user, order_id, body.proof_reference, _ip(request)), True)


@router.post("/orders/{order_id}/confirm")
def order_confirm(order_id: uuid.UUID, request: Request, user=Depends(get_current_user),
                  db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return order_dict(P2POrderService(db, settings).confirm(user, order_id, _ip(request)), True)


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)


@router.post("/orders/{order_id}/cancel")
def order_cancel(order_id: uuid.UUID, request: Request, body: ReasonIn | None = None,
                 user=Depends(get_current_user), db: Session = Depends(get_db),
                 settings: Settings = Depends(get_settings)):
    return order_dict(P2POrderService(db, settings).cancel(user, order_id, body.reason if body else None,
                                                           _ip(request)))


@router.post("/orders/{order_id}/dispute", status_code=201)
def order_dispute(order_id: uuid.UUID, body: ReasonIn, user=Depends(get_current_user),
                  db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    d = P2POrderService(db, settings).open_dispute(user, order_id, body.reason)
    return {"id": str(d.id), "status": d.status.value}


# ---------------------------------------------------------------- parceiro
@router.post("/partner/apply", status_code=201)
def partner_apply(user=Depends(get_current_user), db: Session = Depends(get_db),
                  settings: Settings = Depends(get_settings)):
    return profile_dict(PartnerService(db, settings).apply(user))


@router.get("/partner/me")
def partner_me(user=Depends(get_current_user), db: Session = Depends(get_db),
               settings: Settings = Depends(get_settings)):
    from app.p2p.common import profile_of
    p = profile_of(db, user.id)
    if p is None:
        return {"partner": None, "min_balance_usdc": str(settings.p2p_partner_min_balance_usdc)}
    methods = PartnerService(db, settings).methods_of(p.id)
    return {"partner": profile_dict(p), "min_balance_usdc": str(settings.p2p_partner_min_balance_usdc),
            "methods": [{"method_id": str(m.method_id), "min_local": str(m.min_local), "max_local": str(m.max_local),
                         "active": m.active} for m in methods]}


class OnlineIn(BaseModel):
    online: bool


@router.post("/partner/online")
def partner_online(body: OnlineIn, user=Depends(get_current_user), db: Session = Depends(get_db),
                   settings: Settings = Depends(get_settings)):
    return profile_dict(PartnerService(db, settings).set_online(user, body.online))


@router.post("/partner/heartbeat", status_code=204)
def partner_heartbeat(user=Depends(get_current_user), db: Session = Depends(get_db),
                      settings: Settings = Depends(get_settings)):
    PartnerService(db, settings).heartbeat(user)


class PartnerMethodIn(BaseModel):
    method_id: uuid.UUID
    details: dict
    min_local: Decimal = Field(gt=0)
    max_local: Decimal = Field(gt=0)


@router.post("/partner/methods", status_code=201)
def partner_add_method(body: PartnerMethodIn, user=Depends(get_current_user), db: Session = Depends(get_db),
                       settings: Settings = Depends(get_settings)):
    m = PartnerService(db, settings).add_method(user, body.method_id, body.details, body.min_local, body.max_local)
    return {"id": str(m.id), "method_id": str(m.method_id)}


@router.get("/partner/requests")
def partner_requests(user=Depends(get_current_user), db: Session = Depends(get_db),
                     settings: Settings = Depends(get_settings)):
    svc = P2POrderService(db, settings)
    svc.expire_orders()
    return [order_dict(o) for o in svc.partner_requests(user)]  # sem dados de pagamento até aceitar


@router.get("/partner/orders")
def partner_orders(user=Depends(get_current_user), db: Session = Depends(get_db),
                   settings: Settings = Depends(get_settings)):
    return [order_dict(o, True) for o in P2POrderService(db, settings).partner_orders(user)]


@router.post("/partner/orders/{order_id}/accept")
def partner_accept(order_id: uuid.UUID, request: Request, user=Depends(get_current_user),
                   db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return order_dict(P2POrderService(db, settings).accept(user, order_id, _ip(request)), True)


# ---------------------------------------------------------------- administração
@router.get("/admin/partners")
def admin_partners(status: PartnerStatus | None = None, admin=Depends(require_perm(Perm.P2P_PARTNERS_REVIEW)),
                   db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    out = []
    for p in PartnerService(db, settings).list_profiles(status):
        u = db.get(User, p.user_id)
        out.append({**profile_dict(p), "email": u.email if u else None, "full_name": u.full_name if u else None})
    return out


class ApproveIn(BaseModel):
    per_order_max_usdc: Decimal | None = Field(default=None, gt=0)
    daily_limit_usdc: Decimal | None = Field(default=None, gt=0)


@router.post("/admin/partners/{profile_id}/approve")
def admin_approve(profile_id: uuid.UUID, body: ApproveIn | None = None,
                  admin=Depends(require_perm(Perm.P2P_PARTNERS_REVIEW)), db: Session = Depends(get_db),
                  settings: Settings = Depends(get_settings)):
    return profile_dict(PartnerService(db, settings).approve(
        admin, profile_id, body.per_order_max_usdc if body else None, body.daily_limit_usdc if body else None))


@router.post("/admin/partners/{profile_id}/reject")
def admin_reject(profile_id: uuid.UUID, body: ReasonIn, admin=Depends(require_perm(Perm.P2P_PARTNERS_REVIEW)),
                 db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return profile_dict(PartnerService(db, settings).reject(admin, profile_id, body.reason))


@router.post("/admin/partners/{profile_id}/suspend")
def admin_suspend(profile_id: uuid.UUID, body: ReasonIn, admin=Depends(require_perm(Perm.P2P_PARTNERS_REVIEW)),
                  db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return profile_dict(PartnerService(db, settings).suspend(admin, profile_id, body.reason))


@router.get("/admin/disputes")
def admin_disputes(admin=Depends(require_perm(Perm.P2P_DISPUTES_RESOLVE)), db: Session = Depends(get_db),
                   settings: Settings = Depends(get_settings)):
    out = []
    for d in P2POrderService(db, settings).list_disputes():
        o = db.get(P2POrder, d.order_id)
        out.append({"id": str(d.id), "order_id": str(d.order_id), "reason": d.reason, "status": d.status.value,
                    "created_at": _iso(d.created_at), "auto": d.auto,
                    "order": order_dict(o) if o else None})
    return out


class ResolveIn(BaseModel):
    resolution: DisputeResolution
    note: str | None = Field(default=None, max_length=2000)


@router.post("/admin/disputes/{dispute_id}/resolve")
def admin_resolve(dispute_id: uuid.UUID, body: ResolveIn, admin=Depends(require_perm(Perm.P2P_DISPUTES_RESOLVE)),
                  db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    d = P2POrderService(db, settings).resolve_dispute(admin, dispute_id, body.resolution, body.note)
    return {"id": str(d.id), "status": d.status.value, "resolution": d.resolution.value}


@router.post("/admin/expire")
def admin_expire(admin=Depends(require_perm(Perm.P2P_DISPUTES_RESOLVE)), db: Session = Depends(get_db),
                 settings: Settings = Depends(get_settings)):
    return {"expired": P2POrderService(db, settings).expire_orders()}
