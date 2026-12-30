"""Create the table of saved CVs."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "bbee9630780d"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "resumes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "jsonb_typeof(content) = 'object'", name=op.f("ck_resumes_content_is_object")
        ),
        sa.CheckConstraint("name ~ '\\S'", name=op.f("ck_resumes_name_not_blank")),
        sa.CheckConstraint("version >= 1", name=op.f("ck_resumes_version_positive")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_resumes")),
    )
    op.create_index("uq_resumes_name", "resumes", [sa.literal_column("lower(name)")], unique=True)


def downgrade() -> None:
    op.drop_index("uq_resumes_name", table_name="resumes")
    op.drop_table("resumes")
