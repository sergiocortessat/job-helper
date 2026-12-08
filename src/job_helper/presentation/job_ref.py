"""Referencia de una oferta tal como la escribe la persona: id o URL de LinkedIn."""

import re
from urllib.parse import parse_qsl, urlsplit

from job_helper.shared.errors import InvalidJobRefError

_VIEW_ID = re.compile(r"/jobs/view/(?:[^/?#]*?-)?(\d+)")
_LINKEDIN_HOSTS = ("linkedin.com",)


def parse_job_ref(ref: str) -> str:
    """Id de una oferta a partir de un id numérico o de una URL de oferta de LinkedIn.

    La URL puede ser `/jobs/view/<id>`, `/jobs/view/<slug>-<id>` o llevar `currentJobId=<id>`.
    Cualquier otra cosa lanza `InvalidJobRefError`.
    """
    if ref.isascii() and ref.isdigit():
        return ref
    if not ref or ref != ref.strip() or any(char.isspace() for char in ref):
        raise InvalidJobRefError(ref)
    parts = urlsplit(ref if "//" in ref else f"//{ref}")
    host = (parts.hostname or "").lower()
    if not any(host == base or host.endswith(f".{base}") for base in _LINKEDIN_HOSTS):
        raise InvalidJobRefError(ref)
    match = _VIEW_ID.search(parts.path)
    if match:
        return match.group(1)
    for key, value in parse_qsl(parts.query):
        if key == "currentJobId" and value.isascii() and value.isdigit():
            return value
    raise InvalidJobRefError(ref)
