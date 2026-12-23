"""Registo em etapas, login com Google, país, dados pessoais e telefone."""
from datetime import date

from fastapi import APIRouter, Depends, Request
from pydantic import EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.p2p._deps import get_current_user, get_db
from app.core.config import Settings, get_settings
from app.notifications.email import NotificationService, build_email_backend
from app.onboarding import countries
from app.onboarding.service import OnboardingService
from app.schemas.common import StrictModel
from app.models.user import User
from app.schemas.user import user_out
from app.services.auth import AuthService

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _auth(db: Session, settings: Settings) -> AuthService:
    # registo/sessão não usam o cifrador; só o login com MFA o usa (não passa por aqui)
    return AuthService(db, settings, NotificationService(db, build_email_backend(settings)), None)  # type: ignore[arg-type]


def _tokens(pair) -> dict:
    return {"access_token": pair.access_token, "refresh_token": pair.refresh_token, "token_type": "Bearer",
            "expires_in": pair.expires_in}


@router.get("/config")
def public_config(settings: Settings = Depends(get_settings)):
    return {"google_client_id": settings.google_client_id, "phone_verification_mode": settings.phone_verification_mode,
            "p2p_require_phone": settings.p2p_require_phone, "terms_version": settings.terms_version,
            "min_age": settings.p2p_min_age, "support_email": settings.support_email,
            "support_whatsapp": settings.support_whatsapp}


@router.get("/countries")
def list_countries(all: bool = False, settings: Settings = Depends(get_settings)):
    """`all=true` inclui os países bloqueados (útil para o país de nascimento)."""
    return countries.list_allowed([] if all else settings.blocked_countries)


class SimpleRegisterIn(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    ref: str | None = Field(default=None, max_length=12)  # código de convite


@router.post("/register", status_code=202)
def register(body: SimpleRegisterIn, request: Request, db: Session = Depends(get_db),
             settings: Settings = Depends(get_settings)):
    """Conta só com email e palavra-passe (os restantes dados vêm nas etapas seguintes)."""
    email = body.email.strip().lower()
    existed = db.scalar(select(User).where(User.email == email)) is not None
    _auth(db, settings).register(email=email, password=body.password, full_name=email.split("@")[0][:200] or "Utilizador",
                                 phone=None, country=countries.UNSET, ip=_ip(request))
    if body.ref and not existed:  # associa o convite só a contas novas
        inviter = db.scalar(select(User).where(User.referral_code == body.ref.strip().upper()))
        created = db.scalar(select(User).where(User.email == email))
        if inviter is not None and created is not None and created.referred_by is None and inviter.id != created.id:
            created.referred_by = inviter.id
            db.commit()
    return {"message": "Se os dados forem válidos, enviámos um código de confirmação para o seu email."}


class GoogleIn(StrictModel):
    credential: str = Field(min_length=20, max_length=4096)


@router.post("/google")
def google(body: GoogleIn, request: Request, db: Session = Depends(get_db),
           settings: Settings = Depends(get_settings)):
    pair = OnboardingService(db, settings).google_login(body.credential, _auth(db, settings), _ip(request),
                                                        request.headers.get("user-agent"))
    return _tokens(pair)


class CountryIn(StrictModel):
    country: str = Field(pattern=r"^[A-Za-z]{2}$")


@router.post("/country")
def set_country(body: CountryIn, request: Request, user=Depends(get_current_user), db: Session = Depends(get_db),
                settings: Settings = Depends(get_settings)):
    return user_out(OnboardingService(db, settings).set_country(user, body.country, _ip(request)))


class ProfileIn(StrictModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=7, max_length=24)
    birth_date: date
    birth_country: str = Field(pattern=r"^[A-Za-z]{2}$")
    accept_terms: bool


@router.post("/profile")
def complete_profile(body: ProfileIn, request: Request, user=Depends(get_current_user),
                     db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    u = OnboardingService(db, settings).complete_profile(user, **body.model_dump(), ip=_ip(request))
    return user_out(u)


class DisplayIn(StrictModel):
    display_currency: str | None = Field(default=None, max_length=8)


@router.post("/preferences")
def preferences(body: DisplayIn, user=Depends(get_current_user), db: Session = Depends(get_db),
                settings: Settings = Depends(get_settings)):
    return user_out(OnboardingService(db, settings).set_display_currency(user, body.display_currency))


@router.post("/phone/request")
def phone_request(request: Request, user=Depends(get_current_user), db: Session = Depends(get_db),
                  settings: Settings = Depends(get_settings)):
    mode = OnboardingService(db, settings).request_phone_code(user, _ip(request))
    return {"mode": mode}


class CodeIn(StrictModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


@router.post("/phone/verify")
def phone_verify(body: CodeIn, request: Request, user=Depends(get_current_user), db: Session = Depends(get_db),
                 settings: Settings = Depends(get_settings)):
    return user_out(OnboardingService(db, settings).verify_phone(user, body.code, _ip(request)))
