"""Puntuación de ofertas con un modelo local de Ollama (implementa `Scorer`)."""

from typing import Any

import httpx
import ollama
from langchain_core.exceptions import OutputParserException
from langchain_ollama import ChatOllama
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from job_helper.domain.criteria import Criteria
from job_helper.domain.evidence import is_cited
from job_helper.domain.models import JobPosting, SubScores
from job_helper.shared.errors import ErrorDetail, InvalidScoreError, ScorerUnavailableError

_NOTES = ("stack", "seniority", "workplace_location", "salary", "company_size")
_TAGS_TIMEOUT_SECONDS = 5.0

_SYSTEM_PROMPT = (
    "Eres un reclutador técnico que puntúa ofertas de empleo para una persona concreta. "
    "Puntúa cada aspecto de 0 a 10 comparando la oferta con lo que busca la persona "
    "(perfil y criterios). El perfil describe lo que busca la persona, no la oferta. "
    "Cada motivo tiene como mucho 2 frases, con la forma: la oferta pide…; la persona…. "
    "No deduzcas lo que la oferta no dice ni le atribuyas frases del perfil. "
    "Cada nota trae `evidence`: una cita literal, copiada tal cual de la oferta, que "
    "respalda la nota; nunca una frase del perfil ni inventada. "
    "`company_size` se puntúa con `employee_range` de la oferta; si consta como "
    "`no consta`, vale 5. `salary` es null solo si ni `salary_text` ni la descripción "
    "dan una cifra o un rango; si los dan, puntúalo."
)

_GUIDE = (
    "## Guía de notas\n"
    "- stack: 10 si las tecnologías de la oferta coinciden con las que busca la persona; "
    "5 si coinciden en parte; 0 si no coinciden.\n"
    "- seniority: 10 si el nivel de la oferta es el que busca la persona; 5 si es cercano; "
    "0 si está lejos.\n"
    "- workplace_location: 10 si la modalidad y la ubicación están entre las búsquedas y "
    "ubicaciones de los criterios; 5 si encajan en parte; 0 si no encajan.\n"
    "- salary: 10 si la cifra o el rango de la oferta mejora lo que busca la persona; "
    "5 si es parecido; 0 si es claramente inferior; null si no hay cifra ni rango.\n"
    "- company_size: 10 si `employee_range` es el tamaño que busca la persona; 5 si es "
    "cercano o `employee_range` consta como `no consta`; 0 si está lejos."
)


class _Note(BaseModel):
    model_config = ConfigDict(extra="ignore")

    score: float = Field(ge=0, le=10)
    reason: str
    evidence: str = ""


class _OptionalNote(BaseModel):
    model_config = ConfigDict(extra="ignore")

    score: float | None = Field(ge=0, le=10)
    reason: str
    evidence: str = ""


class ScoreResponse(BaseModel):
    """Esquema de la salida estructurada: las 5 notas de 0 a 10, cada una con su motivo."""

    model_config = ConfigDict(extra="ignore")

    stack: _Note
    seniority: _Note
    workplace_location: _Note
    salary: _OptionalNote
    company_size: _Note


# Tope de generación: una respuesta cortada no parsea y sale como InvalidScoreError.
_MAX_GENERATED_TOKENS = 1500


def build_ollama_chat(model: str, base_url: str) -> Any:
    """Crea el chat de Ollama con salida estructurada. No contacta con Ollama."""
    chat = ChatOllama(
        model=model,
        base_url=base_url,
        reasoning=False,
        temperature=0,
        num_predict=_MAX_GENERATED_TOKENS,
    )
    return chat.with_structured_output(ScoreResponse)


def check_ollama(base_url: str, model: str) -> None:
    """Falla con `ScorerUnavailableError` si Ollama no responde o no tiene el modelo."""
    url = f"{base_url.rstrip('/')}/api/tags"
    try:
        response = httpx.get(url, timeout=_TAGS_TIMEOUT_SECONDS)
        response.raise_for_status()
        names = {_with_tag(str(item["name"])) for item in response.json().get("models", [])}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ScorerUnavailableError(base_url, model, f"Ollama no responde: {error}") from error
    if _with_tag(model) not in names:
        raise ScorerUnavailableError(base_url, model, "el modelo no está descargado")


def release_ollama(base_url: str, model: str) -> None:
    """Pide a Ollama que saque el modelo de memoria ya (`keep_alive: 0`).

    Sin esto, Ollama lo mantiene cargado unos minutos tras la última llamada. Si Ollama
    no responde, no hace nada: el modelo se libera solo al acabar ese plazo.
    """
    url = f"{base_url.rstrip('/')}/api/generate"
    try:
        httpx.post(url, json={"model": model, "keep_alive": 0}, timeout=_TAGS_TIMEOUT_SECONDS)
    except httpx.HTTPError:
        return


def _with_tag(name: str) -> str:
    return name if ":" in name else f"{name}:latest"


class OllamaScorer:
    """Puntúa una oferta con un chat de salida estructurada."""

    def __init__(self, chat: Any, *, base_url: str, model: str) -> None:
        self._chat = chat
        self._base_url = base_url
        self._model = model

    def score(
        self,
        posting: JobPosting,
        profile: str,
        criteria: Criteria,
    ) -> SubScores:
        """Devuelve las notas de la oferta, con un motivo por nota."""
        messages = [
            ("system", _SYSTEM_PROMPT),
            ("human", _build_prompt(posting, profile, criteria)),
        ]
        try:
            raw = self._chat.invoke(messages)
        except OutputParserException as error:
            raise InvalidScoreError(
                posting.job_id, [ErrorDetail(field=None, message=str(error))]
            ) from error
        except ValidationError as error:
            raise InvalidScoreError.from_validation_error(posting.job_id, error) from error
        except (httpx.HTTPError, ollama.ResponseError, ConnectionError, OSError) as error:
            raise ScorerUnavailableError(self._base_url, self._model, str(error)) from error
        return _to_subscores(posting, raw)

    def __repr__(self) -> str:
        return f"OllamaScorer(model={self._model!r}, base_url={self._base_url!r})"


def _to_subscores(posting: JobPosting, raw: object) -> SubScores:
    data = raw.model_dump() if isinstance(raw, BaseModel) else raw
    try:
        response = ScoreResponse.model_validate(data)
    except ValidationError as error:
        raise InvalidScoreError.from_validation_error(posting.job_id, error) from error
    offer_text = _offer_text(posting)
    uncited = tuple(
        name
        for name in _NOTES
        if getattr(response, name).score is not None
        and not is_cited(getattr(response, name).evidence, offer_text)
    )
    return SubScores(
        stack=response.stack.score,
        seniority=response.seniority.score,
        workplace_location=response.workplace_location.score,
        salary=response.salary.score,
        company_size=response.company_size.score,
        reasons={name: getattr(response, name).reason for name in _NOTES},
        uncited=uncited,
    )


def _offer_text(posting: JobPosting) -> str:
    """Texto de la oferta contra el que se busca la cita: los campos con valor (`nombre: valor`)."""
    return _fields(_offer_values(posting), missing=None)


def _offer_values(posting: JobPosting) -> dict[str, object]:
    return posting.model_dump(exclude={"job_id", "url", "company_url"})


def _build_prompt(posting: JobPosting, profile: str, criteria: Criteria) -> str:
    searches = "\n".join(
        f"- {s.keywords} | {s.location} | {', '.join(s.workplace)}" for s in criteria.searches
    )
    locations = "\n".join(
        f"- {name}: {', '.join((name, *group.aliases))}"
        for name, group in criteria.locations.items()
    )
    return "\n\n".join(
        [
            "## Oferta\n" + _fields(_offer_values(posting), missing="no consta"),
            "## Criterios\n"
            f"Búsquedas:\n{searches or '- (ninguna)'}\n"
            f"Ubicaciones (grupos y alias):\n{locations or '- (ninguna)'}\n"
            f"Idiomas aceptados: {', '.join(criteria.languages.accepted)}",
            f"## Perfil (lo que busca la persona)\n{profile}",
            _GUIDE,
        ]
    )


def _fields(values: dict[str, object], *, missing: str | None) -> str:
    """Una línea `nombre: valor` por campo; los `None` salen como `missing` o se omiten."""
    return "\n".join(
        f"{name}: {value if value is not None else missing}"
        for name, value in values.items()
        if value is not None or missing is not None
    )
