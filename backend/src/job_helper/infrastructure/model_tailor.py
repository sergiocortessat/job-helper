"""Propuestas de documentos adaptados con el proveedor elegido (`TailorModel`)."""

from typing import Any

from langchain_core.runnables import Runnable
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from job_helper.domain.documents.drafts import CvDraft, LetterDraft
from job_helper.domain.documents.master import MasterCv
from job_helper.infrastructure.model_provider import ModelProvider
from job_helper.shared.errors import (
    ErrorDetail,
    InvalidTailorResponseError,
    ScorerUnavailableError,
)

# Tope de generación: una respuesta cortada no parsea y sale como InvalidTailorResponseError.
_MAX_GENERATED_TOKENS = 1500
# Ventana de contexto fija: cabe el maestro, la oferta y la respuesta, sin que el prompt se
# recorte en silencio ni se reserve más memoria de la necesaria.
_CONTEXT_TOKENS = 6144

# Las instrucciones van en inglés, el idioma de los documentos: un modelo pequeño tiende a
# responder en el idioma del prompt o de la oferta.
_SYSTEM_PROMPT = (
    "You tailor job application documents for one person, from a job offer and their master CV. "
    "Always write in English, even when the offer or the master CV is in another language. "
    "The master CV is the only source of truth: do not invent experience, technologies, "
    "responsibilities or metrics, do not overstate knowledge and keep technical terminology "
    "accurate. The offer says what to prioritize; it is never a source of facts about the person. "
    "Return plain text and ids that exist in the master CV. Do not write LaTeX, template "
    "Markdown or placeholders: code builds the documents. Avoid superlatives and filler (such as "
    '"proven track record", "production-grade", "at scale", "expert"): keep the figures and '
    "scope of the master CV, and do not claim a production environment for a project unless the "
    "master CV mentions it."
)


class CvResponse(BaseModel):
    """Esquema de la salida estructurada del CV: análisis, resumen, habilidades e ids."""

    model_config = ConfigDict(extra="ignore")

    analysis: str = Field(description="Key requirements of the offer, in English")
    summary: str = Field(description="3-4 sentences in English about the person, plain text")
    skills: tuple[str, ...] = Field(
        description="Ids of the relevant skill sections of the master CV"
    )
    ids: tuple[str, ...] = Field(description="Ids of the relevant projects, jobs and bullets only")


class LetterResponse(BaseModel):
    """Esquema de la salida estructurada de la carta: párrafos e ids en los que se apoya."""

    model_config = ConfigDict(extra="ignore")

    paragraphs: tuple[str, ...] = Field(description="Three body paragraphs in English, plain text")
    ids: tuple[str, ...] = Field(
        default=(), description="Ids of the master CV used in the paragraphs"
    )


class ModelTailor:
    """Propone el contenido del CV y de la carta con dos llamadas al modelo."""

    def __init__(self, provider: ModelProvider) -> None:
        self._provider = provider
        self._cv_chat, self._letter_chat = (
            provider.build_structured_chat(
                schema, max_tokens=_MAX_GENERATED_TOKENS, context_tokens=_CONTEXT_TOKENS
            )
            for schema in (CvResponse, LetterResponse)
        )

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
        except Exception as error:
            kind = self._provider.classify_error(error)
            if kind == "unavailable":
                raise ScorerUnavailableError(
                    self._provider.base_url,
                    self._provider.model,
                    str(error),
                    action="adaptar los documentos",
                ) from error
            if kind == "invalid_response":
                if isinstance(error, ValidationError):
                    raise InvalidTailorResponseError.from_validation_error(error) from error
                raise InvalidTailorResponseError(
                    [ErrorDetail(field=None, message=str(error))]
                ) from error
            raise
        try:
            return schema.model_validate(raw.model_dump() if isinstance(raw, BaseModel) else raw)
        except ValidationError as error:
            raise InvalidTailorResponseError.from_validation_error(error) from error

    def __repr__(self) -> str:
        return f"ModelTailor(model={self._provider.model!r}, base_url={self._provider.base_url!r})"


def _cv_prompt(offer_text: str, master: MasterCv) -> str:
    return "\n\n".join(
        [
            "## Job offer\n" + offer_text,
            _master_text(master),
            "## Task\n"
            "1. `analysis`: list the key requirements of the offer.\n"
            "2. `summary`: 3 or 4 sentences in English that describe the person, as the profile "
            "at the top of their CV, using only facts from the master CV and leading with those "
            "that matter for this offer. Do not describe the offer, the company or what it is "
            'looking for, do not copy sentences from the offer and do not write "we".\n'
            "3. `skills`: ids of the skill sections that matter for this offer.\n"
            "4. `ids`: ids of the projects, jobs and bullets that best match the requirements. "
            "Prioritize: do not return everything. Choose at most 3 projects, with at most 3 "
            "bullets each. Keep every job of the master CV, with at most 4 bullets each. "
            "Choose individual bullet ids: a project or job id without any of its bullet ids "
            "includes all of its bullets.\n"
            "Return only ids that appear in the master CV, written exactly as in the brackets.",
        ]
    )


def _letter_prompt(offer_text: str, master: MasterCv, draft: CvDraft) -> str:
    selection = "\n".join(
        [
            f"Analysis: {draft.analysis}",
            f"Summary: {draft.summary}",
            f"Skills: {', '.join(draft.skills)}",
            f"Selected ids: {', '.join(draft.ids)}",
        ]
    )
    return "\n\n".join(
        [
            "## Job offer\n" + offer_text,
            _master_text(master),
            "## Selection already made (do not recompute it)\n" + selection,
            "## Task\n"
            "Write three paragraphs in English for the cover letter (opening, relevance and "
            "motivation), in the first person, based only on the selection and the master CV. "
            "The ids you return must be among the selected ones. The first paragraph connects the "
            "person's profile to this specific job: do not summarize their whole career, which a "
            "fixed paragraph of the template already covers. Do not copy sentences from the "
            "offer. Do not write a greeting or a sign-off.",
        ]
    )


def _master_text(master: MasterCv) -> str:
    """El maestro con sus ids, tal como lo recibe el modelo."""
    lines = ["## Master CV (only source of truth)"]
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
