"""Congelamento de parceiros, chat, comprovativos, disputas automáticas e convites."""
import sqlalchemy as sa
from alembic import op

revision = "0005_p2p_safety"
down_revision = "0004_onboarding"
branch_labels = None
depends_on = None
_TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    bind = op.get_bind()
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("referral_code", sa.String(12)))
        b.add_column(sa.Column("referred_by", sa.Uuid(), sa.ForeignKey("users.id")))
    op.create_index("ix_users_referral_code", "users", ["referral_code"], unique=True)
    with op.batch_alter_table("partner_profiles") as b:
        b.add_column(sa.Column("frozen_at", _TS))
        b.add_column(sa.Column("frozen_amount", sa.Numeric(20, 4), nullable=False, server_default="0"))
        b.add_column(sa.Column("freeze_reason", sa.String(255)))
    with op.batch_alter_table("p2p_disputes") as b:
        b.add_column(sa.Column("auto", sa.Boolean(), nullable=False, server_default=sa.false()))
    import app.models  # noqa: F401
    from app.database.base import Base
    from app.models import p2p as m
    Base.metadata.create_all(bind, tables=[m.P2PMessage.__table__, m.P2PProof.__table__])


def downgrade() -> None:
    bind = op.get_bind()
    from app.models import p2p as m
    m.P2PProof.__table__.drop(bind, checkfirst=True)
    m.P2PMessage.__table__.drop(bind, checkfirst=True)
    with op.batch_alter_table("p2p_disputes") as b:
        b.drop_column("auto")
    with op.batch_alter_table("partner_profiles") as b:
        for c in ("freeze_reason", "frozen_amount", "frozen_at"):
            b.drop_column(c)
    op.drop_index("ix_users_referral_code", table_name="users")
    with op.batch_alter_table("users") as b:
        b.drop_column("referred_by")
        b.drop_column("referral_code")
