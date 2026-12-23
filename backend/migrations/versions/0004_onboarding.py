"""Onboarding (país, dados pessoais, Google, telefone) + categorias de métodos + dados do pagador P2P."""
import sqlalchemy as sa
from alembic import op

revision = "0004_onboarding"
down_revision = "0003_usdc_p2p"
branch_labels = None
depends_on = None

_TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    bind = op.get_bind()
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("first_name", sa.String(100)))
        b.add_column(sa.Column("last_name", sa.String(100)))
        b.add_column(sa.Column("birth_date", sa.Date()))
        b.add_column(sa.Column("birth_country", sa.String(2)))
        b.add_column(sa.Column("terms_accepted_at", _TS))
        b.add_column(sa.Column("terms_version", sa.String(16)))
        b.add_column(sa.Column("phone_verified_at", _TS))
        b.add_column(sa.Column("onboarding_completed_at", _TS))
        b.add_column(sa.Column("google_sub", sa.String(64)))
        b.add_column(sa.Column("display_currency", sa.String(8)))
    op.create_index("ix_users_google_sub", "users", ["google_sub"], unique=True)
    # utilizadores anteriores já tinham país e nome: não ficam presos no onboarding
    op.execute("UPDATE users SET onboarding_completed_at = created_at WHERE country <> 'ZZ'")

    with op.batch_alter_table("payment_methods") as b:
        b.add_column(sa.Column("category", sa.String(16), nullable=False, server_default="BANK"))
        b.add_column(sa.Column("network", sa.String(32)))
    with op.batch_alter_table("p2p_orders") as b:
        b.add_column(sa.Column("payer_details", sa.JSON()))

    import app.models  # noqa: F401
    from app.database.base import Base
    from app.models import onboarding
    Base.metadata.create_all(bind, tables=[onboarding.PhoneVerification.__table__])


def downgrade() -> None:
    bind = op.get_bind()
    from app.models import onboarding
    onboarding.PhoneVerification.__table__.drop(bind, checkfirst=True)
    with op.batch_alter_table("p2p_orders") as b:
        b.drop_column("payer_details")
    with op.batch_alter_table("payment_methods") as b:
        b.drop_column("network")
        b.drop_column("category")
    op.drop_index("ix_users_google_sub", table_name="users")
    with op.batch_alter_table("users") as b:
        for c in ("display_currency", "google_sub", "onboarding_completed_at", "phone_verified_at", "terms_version",
                  "terms_accepted_at", "birth_country", "birth_date", "last_name", "first_name"):
            b.drop_column(c)
