"""Start the API: `python -m job_helper.main`.

With `--write-openapi` it writes the contract of the API to `backend/openapi.json` instead.
"""

import argparse
import json
import sys
from collections.abc import Sequence

import uvicorn
from fastapi import FastAPI

from job_helper.bootstrap import create_api_services, find_project_root, load_database_url
from job_helper.presentation.api.app import create_app
from job_helper.shared.errors import DatabaseNotConfiguredError

HOST = "127.0.0.1"
PORT = 8000
OWN_ORIGINS = (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}")
WEB_ORIGIN = "http://localhost:3100"
CONTRACT_FILE = "openapi.json"
# The contract does not depend on the database, and the engine does not connect until a query.
_NO_DATABASE_URL = "postgresql://localhost/unused"


def build_app() -> FastAPI:
    """Create the application with the settings of `backend/.env`."""
    services = create_api_services(load_database_url(find_project_root()))
    return create_app(services, allowed_origins=OWN_ORIGINS, web_origins=(WEB_ORIGIN,))


def openapi_document() -> str:
    """Return the text of the contract file. It reads no `.env` and opens no connection."""
    app = create_app(create_api_services(_NO_DATABASE_URL), allowed_origins=OWN_ORIGINS)
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def main(argv: Sequence[str] = ()) -> int:
    """Serve on this machine only, or write the contract file.

    Return 1 if the database is not configured.
    """
    parser = argparse.ArgumentParser(prog="python -m job_helper.main")
    parser.add_argument(
        "--write-openapi", action="store_true", help=f"write {CONTRACT_FILE} and exit"
    )
    if parser.parse_args(argv).write_openapi:
        path = find_project_root() / CONTRACT_FILE
        path.write_text(openapi_document(), encoding="utf-8", newline="\n")
        return 0
    try:
        app = build_app()
    except DatabaseNotConfiguredError as error:
        print(f"{error.code}: {error}", file=sys.stderr)
        return 1
    uvicorn.run(app, host=HOST, port=PORT)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
