"""Keep on each link of an offer its places, its text and its closing date.

A link of an offer that has only one takes those of the offer. The links of an offer with
several stay unknown (NULL): which of them said what was not kept.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "b7e2a4f81c36"
down_revision = "6e1b8d4f92ac"
branch_labels = None
depends_on = None

_COLUMNS = ("worldwide", "regions", "countries", "description", "closes_on")

_CHECKS = {
    "places_known_together": "num_nulls(worldwide, regions, countries) IN (0, 3)",
    "unknown_has_no_details": (
        "worldwide IS NOT NULL OR (description IS NULL AND closes_on IS NULL)"
    ),
    "regions_are_known": (
        "regions <@ ARRAY['europe', 'africa', 'asia', 'middle_east', "
        "'north_america', 'latin_america', 'oceania']"
    ),
    "countries_are_codes": (
        "array_to_string(countries, ',', '?') ~ '^([A-Z]{2}(,[A-Z]{2})*)?$' "
        "AND length(array_to_string(countries, '', '?')) = 2 * cardinality(countries)"
    ),
    "worldwide_has_no_places": (
        "NOT worldwide OR (cardinality(regions) = 0 AND cardinality(countries) = 0)"
    ),
    "description_not_blank": "description ~ '\\S'",
}


def upgrade() -> None:
    op.add_column("offer_sources", sa.Column("worldwide", sa.Boolean(), nullable=True))
    op.add_column("offer_sources", sa.Column("regions", postgresql.ARRAY(sa.Text()), nullable=True))
    op.add_column(
        "offer_sources", sa.Column("countries", postgresql.ARRAY(sa.Text()), nullable=True)
    )
    op.add_column("offer_sources", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("offer_sources", sa.Column("closes_on", sa.Date(), nullable=True))
    for name, condition in _CHECKS.items():
        op.create_check_constraint(op.f(f"ck_offer_sources_{name}"), "offer_sources", condition)
    op.execute(
        """
        UPDATE offer_sources
        SET worldwide = offers.worldwide,
            regions = offers.regions,
            countries = offers.countries,
            description = offers.description,
            closes_on = offers.closes_on
        FROM offers
        WHERE offer_sources.offer_id = offers.id
          AND (
              SELECT count(*) FROM offer_sources AS links WHERE links.offer_id = offers.id
          ) = 1
        """
    )


def downgrade() -> None:
    # Dropping a column also drops the checks on it.
    for name in _COLUMNS:
        op.drop_column("offer_sources", name)
