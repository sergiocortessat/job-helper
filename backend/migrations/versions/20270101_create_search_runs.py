"""Create the table of the searches, and add the comparison key of the offers."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "6e1b8d4f92ac"
down_revision = "a3f9d2c61b47"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Added empty: no real offer is saved yet.
    op.add_column("offers", sa.Column("duplicate_key", sa.Text(), nullable=True))
    op.create_index(op.f("ix_offers_duplicate_key"), "offers", ["duplicate_key"])
    op.create_table(
        "search_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("profile_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sources", postgresql.JSONB(), nullable=False),
        sa.Column("new_count", sa.Integer(), nullable=False),
        sa.Column("already_listed_count", sa.Integer(), nullable=False),
        sa.Column("excluded_by_title_count", sa.Integer(), nullable=False),
        sa.Column("excluded_by_rules_count", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "status IN ('running', 'completed', 'interrupted', 'failed')",
            name=op.f("ck_search_runs_status_is_known"),
        ),
        sa.CheckConstraint(
            "(finished_at IS NULL) = (status = 'running')",
            name=op.f("ck_search_runs_finished_when_not_running"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(sources) = 'array'",
            name=op.f("ck_search_runs_sources_is_array"),
        ),
        sa.CheckConstraint(
            "new_count >= 0 AND already_listed_count >= 0 "
            "AND excluded_by_title_count >= 0 AND excluded_by_rules_count >= 0",
            name=op.f("ck_search_runs_counts_not_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["search_profiles.id"],
            name=op.f("fk_search_runs_profile_id_search_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_search_runs")),
    )
    op.create_index(op.f("ix_search_runs_profile_id"), "search_runs", ["profile_id"])
    op.create_index(
        "uq_search_runs_one_running",
        "search_runs",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'running'"),
    )


def downgrade() -> None:
    op.drop_table("search_runs")
    op.drop_index(op.f("ix_offers_duplicate_key"), table_name="offers")
    op.drop_column("offers", "duplicate_key")
