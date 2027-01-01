"""Create the tables of the offers, their sources and their evaluations."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "a3f9d2c61b47"
down_revision = "d4a7c19e5b02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "offers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("company", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("worldwide", sa.Boolean(), nullable=False),
        sa.Column("regions", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("countries", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("workplace", sa.Text(), nullable=True),
        sa.Column("seniority", sa.Text(), nullable=True),
        sa.Column("contract_type", sa.Text(), nullable=True),
        sa.Column("salary_min", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("salary_max", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("salary_currency", sa.Text(), nullable=True),
        sa.Column("salary_period", sa.Text(), nullable=True),
        sa.Column("posted_on", sa.Date(), nullable=True),
        sa.Column("closes_on", sa.Date(), nullable=True),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("status_changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("title ~ '\\S'", name=op.f("ck_offers_title_not_blank")),
        sa.CheckConstraint("company ~ '\\S'", name=op.f("ck_offers_company_not_blank")),
        sa.CheckConstraint("description ~ '\\S'", name=op.f("ck_offers_description_not_blank")),
        sa.CheckConstraint("seniority ~ '\\S'", name=op.f("ck_offers_seniority_not_blank")),
        sa.CheckConstraint("contract_type ~ '\\S'", name=op.f("ck_offers_contract_type_not_blank")),
        sa.CheckConstraint(
            "salary_min >= 0 AND salary_min <> 'NaN'",
            name=op.f("ck_offers_salary_min_is_amount"),
        ),
        sa.CheckConstraint(
            "salary_max >= 0 AND salary_max <> 'NaN'",
            name=op.f("ck_offers_salary_max_is_amount"),
        ),
        sa.CheckConstraint(
            "salary_min <= salary_max",
            name=op.f("ck_offers_salary_min_not_over_max"),
        ),
        sa.CheckConstraint(
            "salary_currency ~ '^[A-Z]{3}$'",
            name=op.f("ck_offers_salary_currency_is_code"),
        ),
        sa.CheckConstraint(
            "salary_period IN ('hourly', 'weekly', 'fortnightly', 'monthly', 'annual')",
            name=op.f("ck_offers_salary_period_is_known"),
        ),
        sa.CheckConstraint(
            "status IN ('new', 'saved', 'applied', 'interview', 'offer', 'rejected', 'dismissed')",
            name=op.f("ck_offers_status_is_known"),
        ),
        sa.CheckConstraint(
            "workplace IN ('remote', 'hybrid', 'on_site')",
            name=op.f("ck_offers_workplace_is_known"),
        ),
        sa.CheckConstraint(
            "regions <@ ARRAY['europe', 'africa', 'asia', 'middle_east', "
            "'north_america', 'latin_america', 'oceania']",
            name=op.f("ck_offers_regions_are_known"),
        ),
        sa.CheckConstraint(
            "array_to_string(countries, ',', '?') ~ '^([A-Z]{2}(,[A-Z]{2})*)?$' "
            "AND length(array_to_string(countries, '', '?')) = 2 * cardinality(countries)",
            name=op.f("ck_offers_countries_are_codes"),
        ),
        sa.CheckConstraint(
            "NOT worldwide OR (cardinality(regions) = 0 AND cardinality(countries) = 0)",
            name=op.f("ck_offers_worldwide_has_no_places"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_offers")),
    )
    op.create_table(
        "offer_sources",
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("external_id", sa.Text(), nullable=False),
        sa.Column("offer_id", sa.Uuid(), nullable=False),
        sa.Column("page_url", sa.Text(), nullable=False),
        sa.Column("apply_url", sa.Text(), nullable=True),
        sa.CheckConstraint("source ~ '\\S'", name=op.f("ck_offer_sources_source_not_blank")),
        sa.CheckConstraint(
            "external_id ~ '\\S'",
            name=op.f("ck_offer_sources_external_id_not_blank"),
        ),
        sa.CheckConstraint(
            "page_url ~* '^https?://'",
            name=op.f("ck_offer_sources_page_url_is_web_link"),
        ),
        sa.CheckConstraint(
            "apply_url ~* '^https?://'",
            name=op.f("ck_offer_sources_apply_url_is_web_link"),
        ),
        sa.ForeignKeyConstraint(
            ["offer_id"],
            ["offers.id"],
            name=op.f("fk_offer_sources_offer_id_offers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("source", "external_id", name=op.f("pk_offer_sources")),
    )
    op.create_index(op.f("ix_offer_sources_offer_id"), "offer_sources", ["offer_id"])
    op.create_table(
        "evaluations",
        sa.Column("offer_id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("excluded_rule", sa.Text(), nullable=True),
        sa.Column("notices", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.CheckConstraint(
            "passed = (excluded_rule IS NULL)",
            name=op.f("ck_evaluations_rule_only_when_not_passed"),
        ),
        sa.CheckConstraint(
            "excluded_rule ~ '\\S'",
            name=op.f("ck_evaluations_excluded_rule_not_blank"),
        ),
        sa.CheckConstraint(
            "array_position(notices, NULL) IS NULL AND array_position(notices, '') IS NULL",
            name=op.f("ck_evaluations_notices_not_empty"),
        ),
        sa.ForeignKeyConstraint(
            ["offer_id"],
            ["offers.id"],
            name=op.f("fk_evaluations_offer_id_offers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["search_profiles.id"],
            name=op.f("fk_evaluations_profile_id_search_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("offer_id", "profile_id", name=op.f("pk_evaluations")),
    )
    op.create_index(op.f("ix_evaluations_profile_id"), "evaluations", ["profile_id"])


def downgrade() -> None:
    op.drop_table("evaluations")
    op.drop_table("offer_sources")
    op.drop_table("offers")
