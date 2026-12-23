import uuid
from datetime import datetime

from pydantic import Field

from app.core.constants import AccountStatus, IdentityStatus
from app.onboarding.countries import local_currency
from app.schemas.common import ORMModel, StrictModel


class UserOut(ORMModel):
    """Perfil privado (apenas o próprio utilizador ou administração). Nunca inclui hash, MFA ou segredos."""
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    country: str
    status: AccountStatus
    identity_status: IdentityStatus
    email_verified: bool = False
    mfa_enabled: bool
    role: str = "USER"
    created_at: datetime
    last_activity_at: datetime | None
    onboarding_completed: bool = False
    phone_verified: bool = False
    local_currency: str = ""
    display_currency: str | None = None


def user_out(u) -> UserOut:
    return UserOut(id=u.id, email=u.email, full_name=u.full_name, phone=u.phone, country=u.country, status=u.status,
                   identity_status=u.identity_status, email_verified=u.email_verified_at is not None,
                   mfa_enabled=u.mfa_enabled, role=u.role.name, created_at=u.created_at,
                   last_activity_at=u.last_activity_at, onboarding_completed=u.onboarding_completed_at is not None,
                   phone_verified=u.phone_verified_at is not None, local_currency=local_currency(u.country),
                   display_currency=u.display_currency)


class ProfileUpdateIn(StrictModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9 ]{7,20}$")


class SessionOut(ORMModel):
    id: uuid.UUID
    created_at: datetime
    last_seen_at: datetime
    ip_address: str | None
    user_agent: str | None
    current: bool = False
