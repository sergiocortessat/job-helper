"""Start the API: `python -m job_helper.main`."""

import sys

import uvicorn
from fastapi import FastAPI

from job_helper.bootstrap import create_api_services, find_project_root, load_database_url
from job_helper.presentation.api.app import create_app
from job_helper.shared.errors import DatabaseNotConfiguredError

HOST = "127.0.0.1"
PORT = 8000
OWN_ORIGINS = (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}")


def build_app() -> FastAPI:
    """Create the application with the settings of `backend/.env`."""
    services = create_api_services(load_database_url(find_project_root()))
    return create_app(services, allowed_origins=OWN_ORIGINS)


def main() -> int:
    """Serve on this machine only. Return 1 if the database is not configured."""
    try:
        app = build_app()
    except DatabaseNotConfiguredError as error:
        print(f"{error.code}: {error}", file=sys.stderr)
        return 1
    uvicorn.run(app, host=HOST, port=PORT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
