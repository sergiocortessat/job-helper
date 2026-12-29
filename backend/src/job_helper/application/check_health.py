"""Use case: check that the application can work."""

from job_helper.application.ports import DatabaseProbe


def check_health(database: DatabaseProbe) -> None:
    """Return if everything answers; otherwise raise the error that says what fails."""
    database.check()
