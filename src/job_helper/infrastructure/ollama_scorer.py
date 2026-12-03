"""Puntuación de ofertas con un modelo local de Ollama (implementa `Scorer`)."""

from typing import Any

import httpx
import ollama
from langchain_core.exceptions import OutputParserException
from langchain_ollama import ChatOllama
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from job_helper.domain.criteria import Criteria
from job_helper.domain.models import CompanySignals, JobPosting, SubScores
from job_helper.shared.errors import ErrorDetail, InvalidScoreError, ScorerUnavailableError

_NOTES = ("stack", "seniority", "workplace_location", "salary", "company_trust", "company_size")
_TAGS_TIMEOUT_SECONDS = 5.0

_SYSTEM_PROMPT = (
    "Eres un reclutador técnico que puntúa ofertas de empleo para una persona concreta. "
    "Puntúa cada aspecto de 0 a 10 según el perfil y los criterios, y da un motivo breve "
    "por nota. Usa solo los datos de la oferta y de la empresa; si un dato falta, no lo "
    "inventes. `salary` es null si la oferta no indica salario."
)


class _Note(BaseModel):
    model_config = ConfigDict(extra="ignore")

    score: float = Field(ge=0, le=10)
    reason: str


class _OptionalNote(BaseModel):
    model_config = ConfigDict(extra="ignore")

    score: float | None = Field(ge=0, le=10)
    reason: str


class ScoreResponse(BaseModel):
    """Esquema de la salida estructurada: las 6 notas de 0 a 10, cada una con su motivo."""

    model_config = ConfigDict(extra="ignore")

    stack: _Note
    seniority: _Note
    workplace_location: _Note
    salary: _OptionalNote
    company_trust: _Note
    company_size: _Note


def build_ollama_chat(model: str, base_url: str) -> Any:
    """Crea el chat de Ollama con salida estructurada. No contacta con Ollama."""
    chat = ChatOllama(model=model, base_url=base_url, reasoning=False, temperature=0)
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
        signals: CompanySignals,
        profile: str,
        criteria: Criteria,
    ) -> SubScores:
        """Devuelve las notas de la oferta, con un motivo por nota."""
        messages = [
            ("system", _SYSTEM_PROMPT),
            ("human", _build_prompt(posting, signals, profile, criteria)),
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
        return _to_subscores(posting.job_id, raw)

    def __repr__(self) -> str:
        return f"OllamaScorer(model={self._model!r}, base_url={self._base_url!r})"


def _to_subscores(job_id: str, raw: object) -> SubScores:
    data = raw.model_dump() if isinstance(raw, BaseModel) else raw
    try:
        response = ScoreResponse.model_validate(data)
    except ValidationError as error:
        raise InvalidScoreError.from_validation_error(job_id, error) from error
    return SubScores(
        stack=response.stack.score,
        seniority=response.seniority.score,
        workplace_location=response.workplace_location.score,
        salary=response.salary.score,
        company_trust=response.company_trust.score,
        company_size=response.company_size.score,
        reasons={name: getattr(response, name).reason for name in _NOTES},
    )


def _build_prompt(
    posting: JobPosting, signals: CompanySignals, profile: str, criteria: Criteria
) -> str:
    searches = "\n".join(
        f"- {s.keywords} | {s.location} | {', '.join(s.workplace)}" for s in criteria.searches
    )
    locations = "\n".join(
        f"- {name}: {', '.join((name, *group.aliases))}"
        for name, group in criteria.locations.items()
    )
    return "\n\n".join(
        [
            f"## Perfil\n{profile}",
            "## Criterios\n"
            f"Búsquedas:\n{searches or '- (ninguna)'}\n"
            f"Ubicaciones (grupos y alias):\n{locations or '- (ninguna)'}\n"
            f"Idiomas aceptados: {', '.join(criteria.languages.accepted)}",
            "## Oferta\n" + _fields(posting.model_dump(exclude={"job_id", "url", "company_url"})),
            "## Empresa\n" + _fields(signals.model_dump()),
        ]
    )


def _fields(values: dict[str, object]) -> str:
    return "\n".join(
        f"{name}: {value if value is not None else 'no consta'}" for name, value in values.items()
    )
