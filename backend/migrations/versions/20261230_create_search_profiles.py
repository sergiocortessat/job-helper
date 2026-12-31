"""Create the table of search profiles."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "8c41f2a7d5e3"
down_revision = "bbee9630780d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "search_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("resume_id", sa.Uuid(), nullable=False),
        sa.Column("work_country", sa.Text(), nullable=False),
        sa.Column("job_titles", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("filters", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("search_areas", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("looking_for", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "jsonb_typeof(filters) = 'object'", name=op.f("ck_search_profiles_filters_is_object")
        ),
        sa.CheckConstraint(
            "jsonb_typeof(job_titles) = 'array'",
            name=op.f("ck_search_profiles_job_titles_is_array"),
        ),
        sa.CheckConstraint(
            "job_titles <> '[]'", name=op.f("ck_search_profiles_job_titles_not_empty")
        ),
        sa.CheckConstraint("name ~ '\\S'", name=op.f("ck_search_profiles_name_not_blank")),
        sa.CheckConstraint(
            "jsonb_typeof(search_areas) = 'object'",
            name=op.f("ck_search_profiles_search_areas_is_object"),
        ),
        sa.CheckConstraint("version >= 1", name=op.f("ck_search_profiles_version_positive")),
        sa.CheckConstraint(
            "work_country ~ '^[A-Z]{2}$'", name=op.f("ck_search_profiles_work_country_is_code")
        ),
        sa.ForeignKeyConstraint(
            ["resume_id"],
            ["resumes.id"],
            name=op.f("fk_search_profiles_resume_id_resumes"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_search_profiles")),
    )
    op.create_index(
        "uq_search_profiles_name",
        "search_profiles",
        [sa.literal_column("lower(name)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_search_profiles_name", table_name="search_profiles")
    op.drop_table("search_profiles")
