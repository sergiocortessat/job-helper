"""Made-up offers for the end-to-end tests. No company, link or text here is real.

A job title that carries `MARKER` gets the same set of offers, each with that title in its
own, so a test that uses a title of its own sees offers of its own:

- one offer with three links in different countries, from both sources;
- a group of seven cities with a long title;
- a group of three countries whose titles also say "Remote, Hourly";
- one for a region, one for the whole world and one for a country far from the rest;
- one without any optional detail, and one with a text that looks like HTML;
- thirty more, so that the list has more than 25 rows.
"""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.domain.offers.offer import FoundOffer, Offer, OfferSource
from job_helper.domain.profiles.search_profile import JobTitle

MARKER = "e2e"
COMPANY = "Example Labs"
FILLER_COUNT = 30

_CITIES = (
    ("Warsaw", "Poland", "PL"),
    ("Krakow", "Poland", "PL"),
    ("Gdansk", "Poland", "PL"),
    ("Berlin", "Germany", "DE"),
    ("Munich", "Germany", "DE"),
    ("Madrid", "Spain", "ES"),
    ("Valencia", "Spain", "ES"),
)
_COUNTRIES = (("Ireland", "IE"), ("Portugal", "PT"), ("Sweden", "SE"))
_TEXT = """We make invented software for companies that do not exist.

What you will do
- Keep the example services running.
- Write tests for them.

Every person and company in this text is made up."""
_HTML_LIKE_TEXT = """<h1>This is not a heading</h1>

What we offer:

- <b>Not bold</b> &amp; not an entity
- <script>alert("not run")</script>
- <img src="x" onerror="alert(1)">

<a href="javascript:alert(1)">Not a link</a>"""


def marked_titles(job_titles: tuple[JobTitle, ...]) -> list[str]:
    return [job.title for job in job_titles if MARKER in job.title.lower()]


def jobicy_batches(title: str) -> list[OfferBatch]:
    """Saved first, so these are the oldest rows of the list."""
    fillers = tuple(
        _offer("jobicy", title, f"{title}: Filler Project {number:02d}", countries=("ES",))
        for number in range(1, FILLER_COUNT + 1)
    )
    several_links = _several_links("jobicy", title, "a", ("ES",))
    return [OfferBatch(offers=fillers), OfferBatch(offers=(several_links,))]


def himalayas_batches(title: str) -> list[OfferBatch]:
    source = "himalayas"
    long_title = f"{title} for the Customer Onboarding and Internal Tooling Team"
    today = datetime.now(UTC).date()
    offers = [
        _several_links(source, title, "b", ("DE", "PL")),
        _several_links(source, title, "c", ("FR",)),
        *(
            _offer(source, title, f"{long_title} - {city}, {country}", countries=(code,))
            for city, country, code in _CITIES
        ),
        *(
            _offer(
                source, title, f"{title} Helpdesk (Remote, Hourly, {country})", countries=(code,)
            )
            for country, code in _COUNTRIES
        ),
        _offer(source, title, f"{title}: Europe Data Services", regions=("europe",)),
        _offer(source, title, f"{title}: Anywhere Support Desk", worldwide=True),
        _offer(
            source,
            title,
            f"{title}: Northern Office",
            countries=("CA",),
            salary_min=50000,
            salary_max=65000,
            salary_currency="CAD",
            salary_period="annual",
            seniority="Senior",
            contract_type="Full time",
            closes_on=today + timedelta(days=30),
        ),
        _offer(
            source,
            title,
            f"{title}: Bare Listing",
            company=None,
            workplace=None,
            description=None,
            posted_on=None,
        ),
        _offer(
            source,
            title,
            f"{title}: Markup Samples",
            countries=("ES",),
            description=_HTML_LIKE_TEXT,
        ),
    ]
    return [OfferBatch(offers=tuple(offers))]


def closed_offer() -> Offer:
    """A saved offer whose closing date has passed. Every profile lists it."""
    now = datetime.now(UTC)
    yesterday = now.date() - timedelta(days=1)
    return Offer(
        id=uuid4(),
        title="Closed Example Position",
        company=COMPANY,
        worldwide=True,
        regions=(),
        countries=(),
        workplace="remote",
        description=_TEXT,
        salary_min=None,
        salary_max=None,
        salary_currency=None,
        salary_period=None,
        seniority=None,
        contract_type=None,
        posted_on=yesterday - timedelta(days=10),
        closes_on=yesterday,
        added_at=now,
        status="saved",
        status_changed_at=now,
        sources=(_link("jobicy", "closed-example"),),
    )


def _several_links(source: str, title: str, suffix: str, countries: tuple[str, ...]) -> FoundOffer:
    """A copy of the one offer that has several links: they share title and company."""
    return _offer(
        source, title, f"{title}: Billing Platform", countries=countries, link_suffix=suffix
    )


def _offer(
    source: str,
    job_title: str,
    offer_title: str,
    *,
    link_suffix: str = "",
    **changes: object,
) -> FoundOffer:
    """A remote offer with a text, published two days ago. `changes` replaces its details."""
    external_id = _slug(f"{source} {offer_title} {link_suffix}")
    details = {
        "title": offer_title,
        "company": COMPANY,
        "worldwide": False,
        "regions": (),
        "countries": (),
        "workplace": "remote",
        "description": _TEXT,
        "salary_min": None,
        "salary_max": None,
        "salary_currency": None,
        "salary_period": None,
        "seniority": None,
        "contract_type": None,
        "posted_on": datetime.now(UTC).date() - timedelta(days=2),
        "closes_on": None,
        "source": _link(source, external_id),
    }
    return FoundOffer(**{**details, **changes})


def _link(source: str, external_id: str) -> OfferSource:
    return OfferSource(
        source=source,
        external_id=external_id,
        page_url=f"https://example.com/jobs/{external_id}",
        apply_url=None,
    )


def _slug(text: str) -> str:
    return "-".join("".join(char if char.isalnum() else " " for char in text.lower()).split())
