"""URLs de LinkedIn."""

JOBS_VIEW = "https://www.linkedin.com/jobs/view/"


def linkedin_job_url(job_id: str) -> str:
    """URL de la página de una oferta de LinkedIn."""
    return f"{JOBS_VIEW}{job_id}/"
