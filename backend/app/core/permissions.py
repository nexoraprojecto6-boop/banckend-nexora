"""RBAC: permissões por função. É a fonte para o seed das tabelas roles/permissions."""
from enum import StrEnum

from app.core.constants import RoleName


class Perm(StrEnum):
    USERS_READ_ANY = "users:read_any"
    USERS_UPDATE_STATUS = "users:update_status"
    USERS_SET_ROLE = "users:set_role"
    IDENTITY_REVIEW = "identity:review"
    WITHDRAWALS_REVIEW = "withdrawals:review"
    PAYMENTS_REVIEW = "payments:review"
    PAYMENTS_REVERSE = "payments:reverse"
    FRAUD_READ = "fraud:read"
    FRAUD_RESOLVE = "fraud:resolve"
    AUDIT_READ = "audit:read"
    RECONCILIATION_RUN = "reconciliation:run"
    P2P_PARTNERS_REVIEW = "p2p:partners_review"
    P2P_DISPUTES_RESOLVE = "p2p:disputes_resolve"
    FX_MANAGE = "fx:manage"
    P2P_FREEZE_RELEASE = "p2p:freeze_release"   # só ADMIN: libertar saldo congelado de parceiro
    TEST_FUNDS = "p2p:test_funds"                # só ADMIN: crédito de teste (nunca em produção)


ROLE_PERMISSIONS: dict[RoleName, set[Perm]] = {
    RoleName.USER: set(),
    RoleName.OPERATOR: {Perm.USERS_READ_ANY, Perm.IDENTITY_REVIEW, Perm.WITHDRAWALS_REVIEW,
                        Perm.PAYMENTS_REVIEW, Perm.FRAUD_READ, Perm.FRAUD_RESOLVE,
                        Perm.P2P_PARTNERS_REVIEW, Perm.P2P_DISPUTES_RESOLVE},
    RoleName.ADMIN: set(Perm),
}
