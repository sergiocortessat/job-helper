"""Construcción y lectura de URLs de LinkedIn. Funciones puras."""

import re
from collections.abc import Iterable
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit, urlunsplit

from job_helper.shared.errors import PageStructureError

JOBS_HOME = "https://www.linkedin.com/jobs/"
WORKPLACE_WORDS: dict[str, str] = {"remote": "remote", "hybrid": "hybrid", "on_site": "on-site"}
RESULTS_URL = re.compile(r"/jobs/search(?:-results)?(?:/|\?|$)")

_LOGIN_PREFIXES = ("/login", "/authwall", "/checkpoint", "/uas/login", "/signup")
_VIEW_ID = re.compile(r"/jobs/view/(?:[^/?#]*?-)?(\d+)")
_COMPANY_SLUG = re.compile(r"^/company/([^/]+)")


def search_text(keywords: str, workplaces: Iterable[str]) -> str:
    """Texto que se escribe en la caja de búsqueda: palabras clave y modalidades.

    La búsqueda de LinkedIn entiende la modalidad escrita en el texto («remote or hybrid»)
    y la convierte en su filtro. Las modalidades se escriben en el orden recibido.
    """
    words = [WORKPLACE_WORDS[workplace] for workplace in dict.fromkeys(workplaces)]
    if not words:
        return keywords
    return f"{keywords} {' or '.join(words)}"


def with_search_filters(url: str, text: str, geo_id: int) -> str:
    """Pone en la URL de resultados el texto buscado (`keywords`) y la ubicación (`geoId`).

    Quita `currentJobId` y conserva el resto de la query. Tras pulsar Enter, LinkedIn no
    siempre deja el texto en la URL, y sin `keywords` la recarga pierde la búsqueda; la
    ubicación escrita como texto la ignora.
    """
    parts = urlsplit(url)
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key not in {"keywords", "geoId", "currentJobId"}
    ]
    query += [("keywords", text), ("geoId", str(geo_id))]
    encoded = urlencode(query, quote_via=quote)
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
    """URL de la pestaña «About» de una empresa, sin query, fragmento ni subpestaña.

    LinkedIn enlaza a veces otra pestaña (`/company/acme/life/`); se usa solo el nombre.
    """
    parts = urlsplit(company_url)
    path = unquote(parts.path)
    match = _COMPANY_SLUG.match(path)
    if match is None:
        path = path.rstrip("/")
        if not path.endswith("/about"):
            path += "/about"
        return urlunsplit((parts.scheme, parts.netloc, quote(path) + "/", "", ""))
    about = f"/company/{match.group(1)}/about/"
    return urlunsplit((parts.scheme, parts.netloc, quote(about), "", ""))


def is_login_wall(url: str) -> bool:
    """`True` si la URL es una página de inicio de sesión o registro."""
    return urlsplit(url).path.startswith(_LOGIN_PREFIXES)


def strip_query(url: str) -> str:
    """URL con esquema, host y ruta, sin query ni fragmento."""
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
