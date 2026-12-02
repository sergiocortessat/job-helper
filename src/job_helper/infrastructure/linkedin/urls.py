"""Construcción y lectura de URLs de LinkedIn. Funciones puras."""

import re
from collections.abc import Iterable
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit, urlunsplit

from job_helper.shared.errors import PageStructureError

JOBS_HOME = "https://www.linkedin.com/jobs/"
WORKPLACE_CODES: dict[str, str] = {"on_site": "1", "remote": "2", "hybrid": "3"}

_LOGIN_PREFIXES = ("/login", "/authwall", "/checkpoint", "/uas/login", "/signup")
_VIEW_ID = re.compile(r"/jobs/view/(?:[^/?#]*?-)?(\d+)")


def with_workplace_filter(url: str, workplaces: Iterable[str]) -> str:
    """Pone `f_WT` en la URL con los números de las modalidades, ordenados y sin repetidos.

    Sustituye el `f_WT` que ya tuviera y conserva el resto de la query. Sin modalidades,
    devuelve la URL sin `f_WT`.
    """
    codes = sorted({WORKPLACE_CODES[workplace] for workplace in workplaces}, key=int)
    parts = urlsplit(url)
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)]
    query = [(key, value) for key, value in query if key != "f_WT"]
    if codes:
        query.append(("f_WT", ",".join(codes)))
    encoded = urlencode(query, quote_via=quote, safe=",")
    return urlunsplit((parts.scheme, parts.netloc, parts.path, encoded, parts.fragment))


def job_url(job_id: str) -> str:
    """URL de la página de una oferta."""
    return f"https://www.linkedin.com/jobs/view/{job_id}/"


def job_id_from_url(url: str) -> str:
    """Id de una oferta, de `/jobs/view/<id>` o de `currentJobId=<id>`."""
    match = _VIEW_ID.search(urlsplit(url).path)
    if match:
        return match.group(1)
    for key, value in parse_qsl(urlsplit(url).query):
        if key == "currentJobId" and value.isdigit():
            return value
    raise PageStructureError("URL de oferta", ["job_id"])


def company_about_url(company_url: str) -> str:
    """URL de la pestaña «About» de una empresa, sin query ni fragmento."""
    parts = urlsplit(company_url)
    path = unquote(parts.path).rstrip("/")
    if not path.endswith("/about"):
        path += "/about"
    return urlunsplit((parts.scheme, parts.netloc, quote(path) + "/", "", ""))


def is_login_wall(url: str) -> bool:
    """`True` si la URL es una página de inicio de sesión, registro o verificación."""
    return urlsplit(url).path.startswith(_LOGIN_PREFIXES)
