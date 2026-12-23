"""Registo em etapas: país de residência, dados pessoais, termos, telefone e login com Google."""
import secrets
from datetime import UTC, date, datetime, timedelta

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record
from app.core.config import Settings
from app.core.constants import AccountStatus, RoleName
from app.core.exceptions import ForbiddenError, UnauthorizedError, UnprocessableError
from app.core.security import hash_password, hash_token
from app.models.onboarding import PhoneVerification
from app.models.user import User
from app.onboarding import countries
from app.onboarding.phone import get_provider
from app.services.auth import AuthService, TokenPair
from app.services.rbac import get_role

_GOOGLE_JWKS = "https://www.googleapis.com/oauth2/v3/certs"
_GOOGLE_ISS = ["https://accounts.google.com", "accounts.google.com"]
_jwk_client: jwt.PyJWKClient | None = None


def _now() -> datetime:
    return datetime.now(UTC)


def verify_google_credential(credential: str, client_id: str | None) -> dict:
    """Valida o ID token do Google (assinatura, emissor, audiência, validade) sem bibliotecas extra."""
    global _jwk_client
    if not client_id:
        raise UnprocessableError("Login com Google não está configurado.", code="GOOGLE_NOT_CONFIGURED")
    try:
        _jwk_client = _jwk_client or jwt.PyJWKClient(_GOOGLE_JWKS, cache_keys=True)
        key = _jwk_client.get_signing_key_from_jwt(credential).key
        claims = jwt.decode(credential, key, algorithms=["RS256"], audience=client_id,
                            options={"require": ["exp", "iat", "sub"]})
    except Exception as exc:  # assinatura/validade/rede
        raise UnauthorizedError("Credencial Google inválida.", code="INVALID_GOOGLE_TOKEN") from exc
    if claims.get("iss") not in _GOOGLE_ISS:  # validado à mão: funciona em todas as versões do PyJWT
        raise UnauthorizedError("Credencial Google inválida.", code="INVALID_GOOGLE_TOKEN")
    if not claims.get("email") or claims.get("email_verified") is not True:
        raise UnauthorizedError("O email da conta Google não está verificado.", code="INVALID_GOOGLE_TOKEN")
    return claims


class OnboardingService:
    def __init__(self, db: Session, settings: Settings):
        self.db, self.settings = db, settings

    # ------------------------------------------------------------ Google
    def google_login(self, credential: str, auth: AuthService, ip: str | None, user_agent: str | None) -> TokenPair:
        claims = verify_google_credential(credential, self.settings.google_client_id)
        sub, email = claims["sub"], claims["email"].strip().lower()
        user = self.db.scalar(select(User).where(User.google_sub == sub))
        if user is None:
            user = self.db.scalar(select(User).where(User.email == email))
            if user is not None:  # associa à conta existente (Google garante o email verificado)
                if user.mfa_enabled:
                    raise ForbiddenError("Esta conta tem MFA: entre com email, palavra-passe e código.",
                                         code="MFA_REQUIRED")
                user.google_sub = sub
                if user.email_verified_at is None:
                    user.email_verified_at = _now()
            else:
                name = (claims.get("name") or email.split("@")[0])[:200]
                user = User(email=email, password_hash=hash_password(secrets.token_urlsafe(32)), full_name=name,
                            first_name=(claims.get("given_name") or None), last_name=(claims.get("family_name") or None),
                            country=countries.UNSET, google_sub=sub, email_verified_at=_now(),
                            status=AccountStatus.ACTIVE, role_id=get_role(self.db, RoleName.USER).id)
                self.db.add(user)
                self.db.flush()
                auth._create_default_wallet(user)
                record(self.db, action="auth.registered_google", actor_id=user.id, entity_type="user",
                       entity_id=user.id, ip=ip)
            if user.status == AccountStatus.PENDING_VERIFICATION:
                user.status = AccountStatus.ACTIVE
        if user.status != AccountStatus.ACTIVE:
            raise ForbiddenError("Conta indisponível.", code="ACCOUNT_DISABLED")
        user.last_activity_at = _now()
        pair = auth._create_session(user, ip, user_agent)
        record(self.db, action="auth.login_google", actor_id=user.id, ip=ip)
        self.db.commit()
        return pair

    # ------------------------------------------------------------ etapas
    def set_country(self, user: User, code: str, ip: str | None) -> User:
        code = code.upper()
        if not countries.exists(code):
            raise UnprocessableError("País inválido.", code="INVALID_COUNTRY")
        if countries.is_blocked(code, self.settings.blocked_countries):
            raise UnprocessableError("O serviço não está disponível neste país.", code="COUNTRY_NOT_SUPPORTED")
        if user.onboarding_completed_at is not None and user.country != code:
            raise UnprocessableError("Para alterar o país de residência contacte o suporte.", code="COUNTRY_LOCKED")
        user.country = code
        record(self.db, action="onboarding.country_set", actor_id=user.id, ip=ip, details={"country": code})
        self.db.commit()
        return user

    def complete_profile(self, user: User, *, first_name: str, last_name: str, phone: str, birth_date: date,
                         birth_country: str, accept_terms: bool, ip: str | None) -> User:
        if user.country == countries.UNSET:
            raise UnprocessableError("Escolha primeiro o país de residência.", code="COUNTRY_REQUIRED")
        if not accept_terms:
            raise UnprocessableError("É necessário aceitar os termos e condições.", code="TERMS_REQUIRED")
        today = date.today()
        age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
        if age < self.settings.p2p_min_age:
            raise UnprocessableError(f"É necessário ter pelo menos {self.settings.p2p_min_age} anos.", code="UNDERAGE")
        if age > 120:
            raise UnprocessableError("Data de nascimento inválida.", code="INVALID_BIRTH_DATE")
        birth_country = birth_country.upper()
        if not countries.exists(birth_country):
            raise UnprocessableError("País de nascimento inválido.", code="INVALID_COUNTRY")
        try:
            e164 = countries.normalize_phone(phone, user.country)
        except ValueError as exc:
            raise UnprocessableError("Número de telefone inválido.", code="INVALID_PHONE") from exc
        if e164 != user.phone:
            user.phone_verified_at = None
        user.first_name, user.last_name = first_name.strip(), last_name.strip()
        user.full_name = f"{user.first_name} {user.last_name}"[:200]
        user.phone, user.birth_date, user.birth_country = e164, birth_date, birth_country
        user.terms_accepted_at, user.terms_version = _now(), self.settings.terms_version
        if user.onboarding_completed_at is None:
            user.onboarding_completed_at = _now()
        record(self.db, action="onboarding.completed", actor_id=user.id, ip=ip)
        self.db.commit()
        return user

    def set_display_currency(self, user: User, currency: str | None) -> User:
        user.display_currency = currency.upper() if currency else None
        self.db.commit()
        return user

    # ------------------------------------------------------------ telefone
    def request_phone_code(self, user: User, ip: str | None) -> str:
        if not user.phone:
            raise UnprocessableError("Indique primeiro o telefone.", code="PHONE_REQUIRED")
        if self.settings.phone_verification_mode == "off":
            return "off"
        last = self.db.scalar(select(PhoneVerification).where(PhoneVerification.user_id == user.id)
                              .order_by(PhoneVerification.created_at.desc()))
        if last and last.created_at and (_now() - last.created_at) < timedelta(seconds=60):
            raise UnprocessableError("Aguarde um minuto antes de pedir outro código.", code="PHONE_CODE_COOLDOWN")
        provider = get_provider(self.settings)
        code = self.settings.phone_demo_code if self.settings.phone_verification_mode == "demo" \
            else f"{secrets.randbelow(10**6):06d}"
        for old in self.db.scalars(select(PhoneVerification).where(PhoneVerification.user_id == user.id,
                                                                  PhoneVerification.used_at.is_(None))):
            old.used_at = _now()
        self.db.add(PhoneVerification(user_id=user.id, phone=user.phone, code_hash=hash_token(code),
                                      expires_at=_now() + timedelta(minutes=10)))
        provider.send_code(user.phone, code)
        record(self.db, action="onboarding.phone_code_requested", actor_id=user.id, ip=ip)
        self.db.commit()
        return self.settings.phone_verification_mode

    def verify_phone(self, user: User, code: str, ip: str | None) -> User:
        pv = self.db.scalar(select(PhoneVerification).where(PhoneVerification.user_id == user.id,
                                                            PhoneVerification.used_at.is_(None))
                            .order_by(PhoneVerification.created_at.desc()))
        bad = UnprocessableError("Código inválido ou expirado.", code="INVALID_PHONE_CODE")
        if pv is None or pv.expires_at <= _now() or pv.phone != user.phone or pv.attempts >= 5:
            raise bad
        pv.attempts += 1
        if hash_token(code.strip()) != pv.code_hash:
            self.db.commit()
            raise bad
        pv.used_at, user.phone_verified_at = _now(), _now()
        record(self.db, action="onboarding.phone_verified", actor_id=user.id, ip=ip)
        self.db.commit()
        return user
