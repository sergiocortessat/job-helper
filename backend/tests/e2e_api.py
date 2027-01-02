"""Serve the API for the end-to-end tests: `uv run python tests/e2e_api.py`.

It empties the database `job_helper_e2e` and serves the API on port 8100 for a web app on
port 3101. It reads no `.env`, so it cannot reach the real database, and its searches ask no
real job source.
"""

import os
import sys
from collections.abc import Iterator
from pathlib import Path

import uvicorn
from alembic.config import Config
from database_guard import E2E_DATABASE, read_e2e_database_url, require_e2e_database
from database_rebuild import rebuild_database
from sqlalchemy.exc import OperationalError

from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.bootstrap import create_api_services
from job_helper.infrastructure.database.connection import create_database_engine
from job_helper.presentation.api.app import create_app

HOST = "127.0.0.1"
PORT = 8100
OWN_ORIGINS = (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}")
WEB_ORIGIN = "http://localhost:3101"
ALEMBIC_FILE = Path(__file__).resolve().parent.parent / "alembic.ini"


class _EmptySource:
    """A job source that gives nothing, in place of each real one."""

    def fetch(
        self, job_titles: object, areas: object, done_steps: object = ()
    ) -> Iterator[OfferBatch]:
        return iter(())


def main() -> int:
    """Prepare the database and serve. Return 1 if the database does not answer."""
    database_url = read_e2e_database_url(os.environ)
    engine = create_database_engine(database_url)
    try:
        with engine.connect() as connection:
            rebuild_database(connection, Config(ALEMBIC_FILE), require_e2e_database)
    except OperationalError:
        print(
            f"Postgres does not answer or {E2E_DATABASE} does not exist. See docs/COMMANDS.md.",
            file=sys.stderr,
        )
        return 1
    finally:
        engine.dispose()
    services = create_api_services(
        database_url, fetchers={"jobicy": _EmptySource(), "himalayas": _EmptySource()}
    )
    app = create_app(services, allowed_origins=OWN_ORIGINS, web_origins=(WEB_ORIGIN,))
    uvicorn.run(app, host=HOST, port=PORT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
