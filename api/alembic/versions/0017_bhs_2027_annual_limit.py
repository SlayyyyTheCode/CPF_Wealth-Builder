"""official 2027 BHS ($83,000) and the CPF Annual Limit in policy data

- BHS 2027: CPF announced $83,000 on 15 Dec 2026, replacing the 82,555
  growth-assumption estimate carried in the seeded 2027 snapshot.
- rstu_caps gains "annual_limit": 37740 (CPF Annual Limit) on seed-originated
  snapshots, so the web app reads it from policy instead of hardcoding it.

Only SEED-ORIGINATED snapshots are touched (approved_by 'seed' / 'seed-2027');
a snapshot an administrator approved by hand is never overwritten. Literal
values are frozen here on purpose. Data-only; reversible.

Revision ID: 0017_bhs_2027_annual_limit
Revises: 0016_password_reset
Create Date: 2026-12-16
"""
from alembic import op
import sqlalchemy as sa

revision = "0017_bhs_2027_annual_limit"
down_revision = "0016_password_reset"
branch_labels = None
depends_on = None

SEED_TAGS = ("seed", "seed-2027")


def _table():
    return sa.Table("policy_snapshots", sa.MetaData(), autoload_with=op.get_bind())


def _set_annual_limit(present: bool) -> None:
    t = _table()
    bind = op.get_bind()
    for row in bind.execute(sa.select(t.c.id, t.c.rstu_caps).where(t.c.approved_by.in_(SEED_TAGS))):
        caps = dict(row.rstu_caps or {})
        if present:
            caps["annual_limit"] = 37740
        else:
            caps.pop("annual_limit", None)
        bind.execute(t.update().where(t.c.id == row.id).values(rstu_caps=caps))


def _set_bhs_2027(value: int) -> None:
    t = _table()
    op.get_bind().execute(
        t.update().where(t.c.approved_by == "seed-2027", t.c.effective_year == 2027).values(bhs=value)
    )


def upgrade() -> None:
    _set_bhs_2027(83000)
    _set_annual_limit(True)


def downgrade() -> None:
    _set_annual_limit(False)
    _set_bhs_2027(82555)
