"""P2P: comprovativos, chat, congelamento/libertação, reconciliação e modo de teste."""
import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.p2p._deps import get_current_user, get_db, require_perm
from app.api.v1.p2p.router import profile_dict
from app.bootstrap import missing_enums
from app.core.config import Settings, get_settings
from app.core.permissions import Perm
from app.p2p import reconcile, testfunds
from app.p2p.chat import ChatService
from app.p2p.proofs import ProofService
from app.p2p.safety import P2PSafetyService

router = APIRouter(prefix="/p2p", tags=["p2p-safety"])


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _iso(v):
    return v.isoformat() if v else None


# ---------------------------------------------------------------- comprovativos
def _proof_dict(order, p) -> dict:
    return {"id": str(p.id), "filename": p.filename, "content_type": p.content_type, "size": p.size,
            "uploader_role": ProofService.uploader_role(order, p), "created_at": _iso(p.created_at)}


@router.post("/orders/{order_id}/proof", status_code=201)
def upload_proof(order_id: uuid.UUID, request: Request, file: UploadFile = File(...),
                 user=Depends(get_current_user), db: Session = Depends(get_db),
                 settings: Settings = Depends(get_settings)):
    data = file.file.read(settings.p2p_proof_max_bytes + 1)
    svc = ProofService(db, settings)
    p = svc.add(user, order_id, file.filename or "comprovativo", data, _ip(request))
    order, _ = svc.orders.party(user, order_id)
    return _proof_dict(order, p)


@router.get("/orders/{order_id}/proofs")
def list_proofs(order_id: uuid.UUID, user=Depends(get_current_user), db: Session = Depends(get_db),
                settings: Settings = Depends(get_settings)):
    svc = ProofService(db, settings)
    order, _ = svc.orders.party(user, order_id)
    return [_proof_dict(order, p) for p in svc.list_for(order.id)]


def _file_response(p) -> Response:
    return Response(content=p.data, media_type=p.content_type,
                    headers={"Content-Disposition": 'inline; filename="comprovativo"', "X-Content-Type-Options": "nosniff",
                             "Cache-Control": "private, no-store"})


@router.get("/proofs/{proof_id}")
def get_proof(proof_id: uuid.UUID, user=Depends(get_current_user), db: Session = Depends(get_db),
              settings: Settings = Depends(get_settings)):
    return _file_response(ProofService(db, settings).get(user, proof_id, is_admin=False))


@router.get("/admin/proofs/{proof_id}")
def admin_get_proof(proof_id: uuid.UUID, admin=Depends(require_perm(Perm.P2P_DISPUTES_RESOLVE)),
                    db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return _file_response(ProofService(db, settings).get(admin, proof_id, is_admin=True))


@router.get("/admin/orders/{order_id}/proofs")
def admin_list_proofs(order_id: uuid.UUID, admin=Depends(require_perm(Perm.P2P_DISPUTES_RESOLVE)),
                      db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    svc = ProofService(db, settings)
    from app.models.p2p import P2POrder
    order = db.get(P2POrder, order_id)
    return [_proof_dict(order, p) for p in svc.list_for(order_id)] if order else []


# ---------------------------------------------------------------- chat
def _msg_dict(order, m) -> dict:
    return {"id": str(m.id), "sender_role": ChatService.sender_role(order, m), "body": m.body,
            "created_at": _iso(m.created_at)}


@router.get("/orders/{order_id}/messages")
def list_messages(order_id: uuid.UUID, after: datetime | None = None, user=Depends(get_current_user),
                  db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    order, _, rows = ChatService(db, settings).list_for_party(user, order_id, after)
    return [_msg_dict(order, m) for m in rows]


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


@router.post("/orders/{order_id}/messages", status_code=201)
def send_message(order_id: uuid.UUID, body: MessageIn, user=Depends(get_current_user), db: Session = Depends(get_db),
                 settings: Settings = Depends(get_settings)):
    svc = ChatService(db, settings)
    m = svc.send(user, order_id, body.body)
    order, _, _ = svc.list_for_party(user, order_id)
    return _msg_dict(order, m)


@router.get("/admin/orders/{order_id}/messages")
def admin_messages(order_id: uuid.UUID, admin=Depends(require_perm(Perm.P2P_DISPUTES_RESOLVE)),
                   db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    order, rows = ChatService(db, settings).list_for_admin(order_id)
    return [_msg_dict(order, m) for m in rows]


# ---------------------------------------------------------------- congelamento (libertação só admin, auditada)
class ReasonIn(BaseModel):
    reason: str = Field(min_length=10, max_length=500)


@router.post("/admin/partners/{profile_id}/unfreeze")
def admin_unfreeze(profile_id: uuid.UUID, body: ReasonIn, request: Request,
                   admin=Depends(require_perm(Perm.P2P_FREEZE_RELEASE)), db: Session = Depends(get_db),
                   settings: Settings = Depends(get_settings)):
    return profile_dict(P2PSafetyService(db, settings).unfreeze_partner(admin, profile_id, body.reason, _ip(request)))


# ---------------------------------------------------------------- reconciliação P2P
@router.post("/admin/reconciliation/run")
def admin_reconcile(admin=Depends(require_perm(Perm.RECONCILIATION_RUN)), db: Session = Depends(get_db),
                    settings: Settings = Depends(get_settings)):
    return reconcile.run(db, settings, admin)


class OrphanIn(BaseModel):
    wallet_id: uuid.UUID
    amount: Decimal = Field(gt=0)
    reason: str = Field(min_length=10, max_length=500)


@router.post("/admin/reconciliation/release-orphan")
def admin_release_orphan(body: OrphanIn, request: Request, admin=Depends(require_perm(Perm.P2P_FREEZE_RELEASE)),
                         db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return reconcile.release_orphan(db, settings, admin, body.wallet_id, body.amount, body.reason, _ip(request))


# ---------------------------------------------------------------- modo de teste e diagnóstico
@router.get("/admin/test-mode")
def admin_test_mode(admin=Depends(require_perm(Perm.TEST_FUNDS)), settings: Settings = Depends(get_settings)):
    return {"enabled": testfunds.enabled(settings), "environment": settings.environment,
            "max_credit_usdc": str(settings.test_credit_max_usdc), "user_cap_usdc": str(settings.test_credit_user_cap_usdc)}


class TestCreditIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    amount: Decimal = Field(gt=0)


@router.post("/admin/test-credit")
def admin_test_credit(body: TestCreditIn, request: Request, admin=Depends(require_perm(Perm.TEST_FUNDS)),
                      db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return testfunds.credit_test(db, settings, admin, body.email, body.amount, _ip(request))


@router.get("/admin/diagnostics")
def admin_diagnostics(admin=Depends(require_perm(Perm.RECONCILIATION_RUN)), settings: Settings = Depends(get_settings)):
    gaps = missing_enums()
    return {"ok": not gaps, "missing_constants": gaps, "environment": settings.environment,
            "test_features": testfunds.enabled(settings), "phone_verification_mode": settings.phone_verification_mode}
