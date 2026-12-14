"""add member email + password_reset_tokens (self-service password reset)

Additive only: a nullable column and a new table, so code from before this
revision keeps working against the migrated database.

Revision ID: 0016_password_reset
Revises: 0015_admin_login_attempts
Create Date: 2026-12-15
"""
from alembic import op
import sqlalchemy as sa

revision = "0016_password_reset"
down_revision = "0015_admin_login_attempts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("member_profiles", sa.Column("email", sa.String(254), nullable=True))
    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("member_id", sa.Integer(),
                  sa.ForeignKey("member_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("used_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_password_reset_tokens_member_id", "password_reset_tokens", ["member_id"])


def downgrade() -> None:
    op.drop_index("ix_password_reset_tokens_member_id", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")
    with op.batch_alter_table("member_profiles") as batch:
        batch.drop_column("email")
