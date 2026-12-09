"""Propuestas de documentos adaptados con un modelo local de Ollama (`TailorModel`)."""

from typing import Any

import httpx
import ollama
from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import Runnable
from langchain_ollama import ChatOllama
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from job_helper.domain.documents.drafts import CvDraft, LetterDraft
from job_helper.domain.documents.master import MasterCv
from job_helper.shared.errors import (
    ErrorDetail,
    InvalidTailorResponseError,
    ScorerUnavailableError,
)

# Tope de generación: una respuesta cortada no parsea y sale como InvalidTailorResponseError.
_MAX_GENERATED_TOKENS = 1500
# Ventana de contexto fija: cabe el maestro, la oferta y la respuesta, y Ollama no recorta
# el prompt en silencio ni reserva más memoria de la necesaria.
_CONTEXT_TOKENS = 6144

_SYSTEM_PROMPT = (
    "Adaptas documentos de empleo para una persona a partir de una oferta y de su CV maestro. "
    "El maestro es la única fuente de verdad: no inventes experiencia, tecnologías, "
    "responsabilidades ni métricas, no exageres conocimientos y mantén la terminología "
    "técnica correcta. No escribas LaTeX ni Markdown de plantilla, ni marcadores: el código "
    "arma los documentos. Devuelve texto libre e ids que existan en el maestro, sin contenido "
    "ajeno a él. La forma de los documentos no es tu tarea. Escribe sin superlativos ni "
    "fórmulas de relleno (por ejemplo «proven track record», «production-grade», «at scale», "
    "«expert»): usa solo lo que el maestro dice, con sus mismas cifras y su mismo alcance, y "
    "no atribuyas a un proyecto un entorno de producción que el maestro no menciona."
)


class CvResponse(BaseModel):
    """Esquema de la salida estructurada del CV: análisis, resumen, habilidades e ids."""

    model_config = ConfigDict(extra="ignore")

    analysis: str = Field(description="Análisis de la oferta, compartido con la carta")
    summary: str = Field(description="Resumen adaptado, en texto libre y sin formato")
    skills: tuple[str, ...] = Field(description="Ids de secciones de habilidades del maestro")
    ids: tuple[str, ...] = Field(description="Ids de proyectos, puestos y viñetas del maestro")


class LetterResponse(BaseModel):
    """Esquema de la salida estructurada de la carta: párrafos e ids en los que se apoya."""

    model_config = ConfigDict(extra="ignore")

    paragraphs: tuple[str, ...] = Field(description="Párrafos del cuerpo, en texto libre")
    ids: tuple[str, ...] = Field(default=(), description="Ids del maestro usados en los párrafos")


def build_tailor_chats(model: str, base_url: str) -> tuple[Runnable[Any, Any], Runnable[Any, Any]]:
    """Crea los dos chats de salida estructurada, uno por documento. No contacta con Ollama."""

    def build(schema: type[BaseModel]) -> Runnable[Any, Any]:
        chat = ChatOllama(
            model=model,
            base_url=base_url,
            reasoning=False,
            temperature=0,
            num_predict=_MAX_GENERATED_TOKENS,
            num_ctx=_CONTEXT_TOKENS,
        )
        return chat.with_structured_output(schema)

    return build(CvResponse), build(LetterResponse)


class OllamaTailorModel:
    """Propone el contenido del CV y de la carta con dos llamadas a Ollama."""

    def __init__(
        self,
        cv_chat: Runnable[Any, Any],
        letter_chat: Runnable[Any, Any],
        *,
        base_url: str,
        model: str,
    ) -> None:
        self._cv_chat = cv_chat
        self._letter_chat = letter_chat
        self._base_url = base_url
        self._model = model

    def tailor_cv(self, offer_text: str, master: MasterCv) -> CvDraft:
        """Devuelve el análisis, el resumen, las habilidades y la selección de ids."""
        messages = [("system", _SYSTEM_PROMPT), ("human", _cv_prompt(offer_text, master))]
        response = self._invoke(self._cv_chat, messages, CvResponse)
        return CvDraft(response.summary, response.skills, response.ids, response.analysis)

    def tailor_letter(self, offer_text: str, master: MasterCv, draft: CvDraft) -> LetterDraft:
        """Devuelve los párrafos con el análisis y la selección ya calculados por `tailor_cv`."""
        messages = [
            ("system", _SYSTEM_PROMPT),
            ("human", _letter_prompt(offer_text, master, draft)),
        ]
        response = self._invoke(self._letter_chat, messages, LetterResponse)
        return LetterDraft(response.paragraphs, response.ids)

    def _invoke[T: BaseModel](
        self, chat: Runnable[Any, Any], messages: list[tuple[str, str]], schema: type[T]
    ) -> T:
        try:
            raw = chat.invoke(messages)
        except OutputParserException as error:
            raise InvalidTailorResponseError(
                [ErrorDetail(field=None, message=str(error))]
            ) from error
        except ValidationError as error:
            raise InvalidTailorResponseError.from_validation_error(error) from error
        except (httpx.HTTPError, ollama.ResponseError, ConnectionError, OSError) as error:
            raise ScorerUnavailableError(
                self._base_url, self._model, str(error), action="adaptar los documentos"
            ) from error
        try:
            return schema.model_validate(raw.model_dump() if isinstance(raw, BaseModel) else raw)
        except ValidationError as error:
            raise InvalidTailorResponseError.from_validation_error(error) from error

    def __repr__(self) -> str:
        return f"OllamaTailorModel(model={self._model!r}, base_url={self._base_url!r})"


def _cv_prompt(offer_text: str, master: MasterCv) -> str:
    return "\n\n".join(
        [
            "## Oferta\n" + offer_text,
            _master_text(master),
            "## Tarea\n"
            "Analiza la oferta, escribe un resumen adaptado y elige los ids del maestro más "
            "relevantes. `skills` son ids de secciones de habilidades; `ids` son ids de "
            "proyectos, puestos y viñetas. Devuelve solo ids que aparezcan en el maestro.",
        ]
    )


def _letter_prompt(offer_text: str, master: MasterCv, draft: CvDraft) -> str:
    selection = "\n".join(
        [
            f"Análisis: {draft.analysis}",
            f"Resumen: {draft.summary}",
            f"Habilidades: {', '.join(draft.skills)}",
            f"Ids seleccionados: {', '.join(draft.ids)}",
        ]
    )
    return "\n\n".join(
        [
            "## Oferta\n" + offer_text,
            _master_text(master),
            "## Selección ya calculada (no la recalcula)\n" + selection,
            "## Tarea\n"
            "Escribe tres párrafos para la carta (apertura, relevancia y motivación) apoyados "
            "solo en la selección y en el maestro. Los ids que devuelvas deben estar entre los "
            "seleccionados. El primer párrafo conecta tu perfil con este puesto concreto: "
            "no resumas tu trayectoria general, que ya cuenta un párrafo fijo de la plantilla. "
            "No escribas LaTeX ni Markdown de plantilla.",
        ]
    )


def _master_text(master: MasterCv) -> str:
    """El maestro con sus ids, tal como lo recibe el modelo."""
    lines = ["## Maestro (única fuente de verdad)"]
    for section in master.sections:
        label = f"[{section.id}] " if section.is_skill else ""
        lines.append(f"- {label}{section.title}: {section.text}")
    for project in master.projects:
        lines.append(f"- [{project.id}] {project.title} ({project.note})")
        lines += [f"  - [{bullet.id}] {bullet.text}" for bullet in project.bullets]
    for role in master.roles:
        lines.append(
            f"- [{role.id}] {role.title} | {role.period} | {role.company} | {role.location}"
        )
        lines += [f"  - [{bullet.id}] {bullet.text}" for bullet in role.bullets]
    return "\n".join(lines)
