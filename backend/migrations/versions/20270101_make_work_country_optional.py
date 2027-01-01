"""Let a search profile have no country of work."""

import sqlalchemy as sa
from alembic import op

revision = "d4a7c19e5b02"
down_revision = "8c41f2a7d5e3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("search_profiles", "work_country", existing_type=sa.Text(), nullable=True)


def downgrade() -> None:
    # Fails while a profile has no country: no country is invented for it.
    op.alter_column("search_profiles", "work_country", existing_type=sa.Text(), nullable=False)
