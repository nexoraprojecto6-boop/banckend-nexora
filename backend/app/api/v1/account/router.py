"""Conta: convites (código de referência) e contactos de suporte."""
import secrets

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.p2p._deps import get_current_user, get_db
from app.core.config import Settings, get_settings
from app.models.user import User

router = APIRouter(prefix="/account", tags=["account"])
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sem 0/O/1/I


def _new_code() -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(8))


@router.get("/referral")
def referral(user=Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.referral_code:
        for _ in range(5):
            user.referral_code = _new_code()
            try:
                db.commit()
                break
            except IntegrityError:
                db.rollback()
                user = db.get(User, user.id)
                user.referral_code = None
    invited = db.scalar(select(func.count()).select_from(User).where(User.referred_by == user.id)) or 0
    return {"code": user.referral_code, "invited": invited}


@router.get("/support")
def support(user=Depends(get_current_user), settings: Settings = Depends(get_settings)):
    return {"email": settings.support_email, "whatsapp": settings.support_whatsapp}
