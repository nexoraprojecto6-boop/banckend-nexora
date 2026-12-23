"""Arranque automático e manutenção, sem worker nem edição do main.py.

É executado como dependência de TODAS as rotas da API (ver api/v1/router.py): o primeiro pedido (o health check do
Render chega segundos após o arranque) cria o admin inicial e sincroniza permissões; depois, a cada
MAINTENANCE_INTERVAL_SECONDS, aplica prazos de ordens e congelamentos automáticos."""
import sys
import threading
import time
from datetime import UTC, datetime

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.p2p._deps import get_db
from app.audit.service import record
from app.core.config import Settings, get_settings
from app.core.constants import AccountStatus, RoleName
from app.core.permissions import ROLE_PERMISSIONS, Perm
from app.core.security import hash_password, validate_password_policy
from app.finance.ledger.service import LedgerService
from app.models.user import Permission, Role, User
from app.services.rbac import get_role

_lock = threading.Lock()
_state = {"booted": False, "retry_at": 0.0, "last_tick": 0.0}
REQUIRED_ENUMS = {"LedgerAccountKind": ["PLATFORM_FEES"],
                  "LedgerTxType": ["P2P_ESCROW_HOLD", "P2P_ESCROW_RELEASE", "P2P_SETTLEMENT"]}


def _log(msg: str) -> None:
    print(f"[BOOTSTRAP] {msg}", file=sys.stderr, flush=True)


def missing_enums() -> list[str]:
    from app.core import constants
    return [f"{cls}.{name}" for cls, names in REQUIRED_ENUMS.items() for name in names
            if not hasattr(getattr(constants, cls), name)]


def sync_permissions(db: Session) -> None:
    """Igual ao seed de funções/permissões (idempotente): garante as permissões novas nos papéis."""
    perms = {p.code: p for p in db.scalars(select(Permission))}
    for perm in Perm:
        if perm.value not in perms:
            perms[perm.value] = Permission(code=perm.value)
            db.add(perms[perm.value])
    db.flush()
    roles = {r.name: r for r in db.scalars(select(Role))}
    for name, allowed in ROLE_PERMISSIONS.items():
        role = roles.get(name.value)
        if role is None:
            role = Role(name=name.value)
            db.add(role)
            role.permissions = []
        existing = {p.code for p in role.permissions}
        role.permissions.extend(perms[p.value] for p in allowed if p.value not in existing)
    db.flush()


def ensure_admin(db: Session, settings: Settings) -> None:
    email = (settings.admin_email or "").strip().lower()
    pwd = settings.admin_password
    if not email or not pwd:
        return
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        if not settings.admin_reset_password:
            return  # nunca altera um utilizador existente por defeito
        validate_password_policy(pwd)
        user.password_hash, user.password_changed_at = hash_password(pwd), datetime.now(UTC)
        user.failed_login_attempts, user.locked_until = 0, None
        user.role_id = get_role(db, RoleName.ADMIN).id
        user.status = AccountStatus.ACTIVE
        record(db, action="bootstrap.admin_password_reset", actor_id=user.id, entity_type="user", entity_id=user.id)
        _log(f"Palavra-passe do admin {email} reposta. DESLIGUE ADMIN_RESET_PASSWORD e remova ADMIN_PASSWORD.")
        return
    validate_password_policy(pwd)  # recusa palavras-passe fracas
    now = datetime.now(UTC)
    user = User(email=email, password_hash=hash_password(pwd), full_name=settings.admin_name[:200],
                first_name=settings.admin_name[:100], last_name="", country=settings.admin_country.upper(),
                status=AccountStatus.ACTIVE, email_verified_at=now, onboarding_completed_at=now,
                role_id=get_role(db, RoleName.ADMIN).id)
    db.add(user)
    db.flush()
    record(db, action="bootstrap.admin_created", actor_id=user.id, entity_type="user", entity_id=user.id)
    _log(f"Admin {email} criado. Remova ADMIN_PASSWORD das variáveis e ative o MFA.")


def _boot(db: Session, settings: Settings) -> None:
    sync_permissions(db)
    gaps = missing_enums()
    if gaps:
        _log("ERRO: faltam valores em core/constants.py: " + ", ".join(gaps) +
             " (acrescente-os como X = \"X\" nos enums respetivos). O P2P não funciona sem eles.")
    else:
        ledger = LedgerService(db)
        from app.p2p.orders import P2POrderService
        for ccy in settings.supported_currencies:
            ledger.system_account(ccy)
            P2POrderService(db, settings).platform_account(ccy)
    ensure_admin(db, settings)
    db.commit()


def bootstrap_once(db: Session = Depends(get_db), settings: Settings = Depends(get_settings)) -> None:
    if settings.environment == "test":
        return
    now = time.monotonic()
    if _state["booted"] and now - _state["last_tick"] < settings.maintenance_interval_seconds:
        return
    if not _lock.acquire(blocking=False):
        return
    try:
        if not _state["booted"]:
            if now < _state["retry_at"]:
                return
            try:
                _boot(db, settings)
                _state["booted"] = True
            except Exception as exc:  # não impede a API; tenta de novo passado 60 s
                db.rollback()
                _state["retry_at"] = now + 60
                _log(f"falhou ({type(exc).__name__}: {exc})")
                return
        _state["last_tick"] = now
        if missing_enums():
            return
        try:
            from app.p2p.safety import P2PSafetyService
            svc = P2PSafetyService(db, settings)
            expired, frozen = svc.expire_orders(), svc.auto_freeze_overdue()
            if expired or frozen:
                _log(f"manutenção: {expired} ordens expiradas, {frozen} congelamentos automáticos")
        except Exception as exc:
            db.rollback()
            _log(f"manutenção falhou ({type(exc).__name__}: {exc})")
    finally:
        _lock.release()
