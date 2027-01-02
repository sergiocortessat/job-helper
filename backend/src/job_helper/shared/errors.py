"""Catálogo de errores del proyecto, con categoría (`kind`) y código (`code`) estables."""

import os
from datetime import datetime
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, ValidationError


class ErrorDetail(BaseModel):
    """Un fallo concreto: el campo afectado, el mensaje y el valor recibido."""

    model_config = ConfigDict(frozen=True)

    field: str | None
    message: str
    value: object | None = None


class JobHelperError(Exception):
    """Base de los errores propios del proyecto."""

    kind: ClassVar[str]
    code: ClassVar[str]

    def __init__(self, message: str, details: list[ErrorDetail] | None = None) -> None:
        self.details: list[ErrorDetail] = list(details or [])
        super().__init__(message)

    def __str__(self) -> str:
        lines = [super().__str__()]
        for detail in self.details:
            field = detail.field if detail.field is not None else "(raíz)"
            lines.append(f"  - {field}: {detail.message}")
        return "\n".join(lines)


def _details_from(error: ValidationError) -> list[ErrorDetail]:
    """Un detalle por cada error de Pydantic, con el campo como ruta con puntos."""
    return [
        ErrorDetail(
            field=".".join(str(part) for part in item["loc"]) or None,
            message=item["msg"],
            value=item.get("input"),
        )
        for item in error.errors(include_url=False)
    ]


class InvalidCriteriaError(JobHelperError):
    """El fichero de criterios no se puede leer o no cumple el esquema."""

    kind: ClassVar[str] = "VALIDATION"
    code: ClassVar[str] = "INVALID_CRITERIA"

    def __init__(self, source: str | os.PathLike[str], details: list[ErrorDetail]) -> None:
        self.source = os.fspath(source)
        super().__init__(f"Criterios no válidos en {self.source}", details)

    @classmethod
    def from_validation_error(
        cls, error: ValidationError, source: str | os.PathLike[str]
    ) -> "InvalidCriteriaError":
        """Crea un detalle por cada error de Pydantic, con el campo como ruta con puntos."""
        return cls(source, _details_from(error))


class BrowserUnavailableError(JobHelperError):
    """No hay un Chrome al que conectarse por CDP."""

    kind: ClassVar[str] = "UNAVAILABLE"
    code: ClassVar[str] = "BROWSER_UNAVAILABLE"

    def __init__(self, cdp_url: str, reason: str) -> None:
        self.cdp_url = cdp_url
        super().__init__(
            f"No se pudo conectar con Chrome en {cdp_url}: {reason}",
            [ErrorDetail(field="cdp_url", message=reason, value=cdp_url)],
        )


class LoginRequiredError(JobHelperError):
    """LinkedIn pide iniciar sesión."""

    kind: ClassVar[str] = "UNAUTHENTICATED"
    code: ClassVar[str] = "LOGIN_REQUIRED"

    def __init__(self) -> None:
        super().__init__(
            "LinkedIn pide iniciar sesión. Inicia sesión a mano en el Chrome "
            "lanzado con scripts/start-chrome.sh y vuelve a intentarlo."
        )


class RunBlockedError(JobHelperError):
    """LinkedIn mostró una señal de riesgo y el día se detuvo."""

    kind: ClassVar[str] = "UNAVAILABLE"
    code: ClassVar[str] = "RUN_BLOCKED"

    def __init__(self, signal: str, *, already_blocked: bool = False) -> None:
        self.signal = signal
        if already_blocked:
            message = (
                f"data/run-block ya existía por una señal de riesgo anterior "
                f"({signal}): no se ejecuta nada. Revisa LinkedIn a mano y borra "
                "el fichero para volver a ejecutar."
            )
        else:
            message = (
                f"LinkedIn mostró una señal de riesgo ({signal}) y el día se "
                "detuvo. Se escribe data/run-block: revisa LinkedIn a mano y "
                "borra el fichero para volver a ejecutar."
            )
        super().__init__(
            message,
            [ErrorDetail(field="signal", message="señal de riesgo", value=signal)],
        )


class LimitReachedError(JobHelperError):
    """Se alcanzó un límite de la ejecución."""

    kind: ClassVar[str] = "LIMIT"
    code: ClassVar[str] = "LIMIT_REACHED"

    def __init__(self, limit: str, value: int) -> None:
        self.limit = limit
        super().__init__(
            f"Límite alcanzado: {limit} = {value}",
            [ErrorDetail(field=limit, message="límite alcanzado", value=value)],
        )


class ConfigNotFoundError(JobHelperError):
    """Falta un fichero de configuración."""

    kind: ClassVar[str] = "NOT_FOUND"
    code: ClassVar[str] = "CONFIG_NOT_FOUND"

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self.path = os.fspath(path)
        super().__init__(
            f"No se encontró el fichero de configuración {self.path}",
            [ErrorDetail(field="path", message="fichero ausente", value=self.path)],
        )


class PageStructureError(JobHelperError):
    """La página de LinkedIn no tiene la estructura esperada."""

    kind: ClassVar[str] = "UNEXPECTED"
    code: ClassVar[str] = "PAGE_STRUCTURE"

    def __init__(self, page: str, missing: list[str]) -> None:
        self.page = page
        super().__init__(
            f"Estructura inesperada en {page}",
            [ErrorDetail(field=name, message="falta en la página") for name in missing],
        )


class ScorerUnavailableError(JobHelperError):
    """El proveedor del modelo no responde o no tiene el modelo."""

    kind: ClassVar[str] = "UNAVAILABLE"
    code: ClassVar[str] = "SCORER_UNAVAILABLE"

    def __init__(self, base_url: str, model: str, reason: str, action: str = "puntuar") -> None:
        self.base_url = base_url
        self.model = model
        super().__init__(
            f"No se pudo {action} con {model} en {base_url}: {reason}",
            [
                ErrorDetail(field="base_url", message=reason, value=base_url),
                ErrorDetail(field="model", message=reason, value=model),
            ],
        )


class UnknownModelProviderError(JobHelperError):
    """`MODEL_PROVIDER` nombra un proveedor que no está registrado."""

    kind: ClassVar[str] = "VALIDATION"
    code: ClassVar[str] = "UNKNOWN_MODEL_PROVIDER"

    def __init__(self, name: str, available: tuple[str, ...]) -> None:
        self.name = name
        self.available = available
        admitted = ", ".join(available)
        super().__init__(
            f"Proveedor de modelos desconocido: {name!r}. Valores admitidos: {admitted}",
            [
                ErrorDetail(
                    field="MODEL_PROVIDER", message=f"se esperaba uno de: {admitted}", value=name
                )
            ],
        )


class InvalidScoreError(JobHelperError):
    """La respuesta del modelo no cumple el esquema o se sale de rango."""

    kind: ClassVar[str] = "UNEXPECTED"
    code: ClassVar[str] = "INVALID_SCORE"

    def __init__(self, job_id: str, details: list[ErrorDetail]) -> None:
        self.job_id = job_id
        super().__init__(
            f"Respuesta del modelo no válida para la oferta {job_id}",
            [ErrorDetail(field="job_id", message="oferta sin puntuar", value=job_id), *details],
        )

    @classmethod
    def from_validation_error(cls, job_id: str, error: ValidationError) -> "InvalidScoreError":
        """Crea un detalle por cada error de Pydantic, con el campo como ruta con puntos."""
        return cls(job_id, _details_from(error))


class InvalidJobRefError(JobHelperError):
    """La referencia a una oferta no es un id ni una URL de oferta de LinkedIn."""

    kind: ClassVar[str] = "VALIDATION"
    code: ClassVar[str] = "INVALID_JOB_REF"

    def __init__(self, ref: str) -> None:
        self.ref = ref
        super().__init__(
            f"Referencia de oferta no válida: {ref!r}",
            [
                ErrorDetail(
                    field="ref",
                    message="se esperaba un id numérico o una URL de oferta de LinkedIn",
                    value=ref,
                )
            ],
        )


class SemanticMemoryError(JobHelperError):
    """La memoria semántica no se puede abrir o falla al leer o escribir."""

    kind: ClassVar[str] = "UNAVAILABLE"
    code: ClassVar[str] = "SEMANTIC_MEMORY_UNAVAILABLE"

    def __init__(self, reason: str) -> None:
        super().__init__(
            f"La memoria semántica no está disponible: {reason}",
            [ErrorDetail(field="memory", message=reason)],
        )


class DataStoreError(JobHelperError):
    """Un almacén de ficheros o de SQLite de `data/` no se puede leer o escribir."""

    kind: ClassVar[str] = "UNAVAILABLE"
    code: ClassVar[str] = "DATA_STORE_UNAVAILABLE"

    def __init__(self, store: str, reason: str) -> None:
        self.store = store
        super().__init__(
            f"El almacén {store} no está disponible: {reason}",
            [ErrorDetail(field="store", message=reason, value=store)],
        )


class OfferTextNotFoundError(JobHelperError):
    """La oferta no tiene recorte guardado en la memoria semántica."""

    kind: ClassVar[str] = "NOT_FOUND"
    code: ClassVar[str] = "OFFER_TEXT_NOT_FOUND"

    def __init__(self, job_id: str) -> None:
        self.job_id = job_id
        super().__init__(
            f"No hay texto guardado de la oferta {job_id}",
            [ErrorDetail(field="job_id", message="texto de la oferta ausente", value=job_id)],
        )


class InvalidTailorResponseError(JobHelperError):
    """La respuesta del modelo o la plantilla impiden armar los documentos adaptados."""

    kind: ClassVar[str] = "UNEXPECTED"
    code: ClassVar[str] = "INVALID_TAILOR_RESPONSE"

    def __init__(self, details: list[ErrorDetail]) -> None:
        super().__init__("No se pudieron armar los documentos adaptados", details)

    @classmethod
    def from_validation_error(cls, error: ValidationError) -> "InvalidTailorResponseError":
        """Crea un detalle por cada error de Pydantic, con el campo como ruta con puntos."""
        return cls(_details_from(error))


class DatabaseNotConfiguredError(JobHelperError):
    """`DATABASE_URL` is missing or is not a Postgres address."""

    kind: ClassVar[str] = "VALIDATION"
    code: ClassVar[str] = "DATABASE_NOT_CONFIGURED"

    def __init__(self, reason: str) -> None:
        super().__init__(
            f"The database is not configured: {reason}",
            [ErrorDetail(field="DATABASE_URL", message=reason)],
        )


class DatabaseUnavailableError(JobHelperError):
    """Postgres does not answer. The message never carries the address or the password."""

    kind: ClassVar[str] = "UNAVAILABLE"
    code: ClassVar[str] = "DATABASE_UNAVAILABLE"

    def __init__(self) -> None:
        super().__init__("The database does not answer. Check that Postgres is running.")


class DatabaseRejectedDataError(JobHelperError):
    """A rule of the database stopped a write that the code had accepted.

    It names the constraint and never the row, because the row holds personal data.
    """

    kind: ClassVar[str] = "UNEXPECTED"
    code: ClassVar[str] = "DATABASE_REJECTED_DATA"

    def __init__(self, constraint: str | None) -> None:
        self.constraint = constraint
        super().__init__(
            "The database rejected the data.",
            [ErrorDetail(field=constraint, message="this rule was not met")],
        )


class InvalidResumeFileError(JobHelperError):
    """The file to import is not a CV in the expected format."""

    kind: ClassVar[str] = "VALIDATION"
    code: ClassVar[str] = "INVALID_RESUME_FILE"

    def __init__(self, reason: str) -> None:
        super().__init__(
            f"The file could not be read as a CV: {reason}",
            [ErrorDetail(field="file", message=reason)],
        )


class InvalidResumeError(JobHelperError):
    """The CV has empty texts, or ids that are repeated or unknown."""

    kind: ClassVar[str] = "VALIDATION"
    code: ClassVar[str] = "INVALID_RESUME"

    def __init__(self, details: list[ErrorDetail]) -> None:
        super().__init__("The CV is not valid.", details)


class ResumeNotFoundError(JobHelperError):
    """There is no saved CV with that id."""

    kind: ClassVar[str] = "NOT_FOUND"
    code: ClassVar[str] = "RESUME_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("There is no saved CV with that id.")


class ResumeNameTakenError(JobHelperError):
    """Another saved CV has the same name."""

    kind: ClassVar[str] = "CONFLICT"
    code: ClassVar[str] = "RESUME_NAME_TAKEN"

    def __init__(self) -> None:
        super().__init__(
            "Another CV already has that name.",
            [ErrorDetail(field="name", message="choose a different name")],
        )


class ResumeChangedError(JobHelperError):
    """The CV was edited after the version this edit started from."""

    kind: ClassVar[str] = "CONFLICT"
    code: ClassVar[str] = "RESUME_CHANGED"

    def __init__(self) -> None:
        super().__init__(
            "The CV changed since you opened it. Read it again before you try again.",
            [ErrorDetail(field="version", message="it is not the current version")],
        )


class ResumeInUseError(JobHelperError):
    """A search profile uses the CV, so it cannot be deleted."""

    kind: ClassVar[str] = "CONFLICT"
    code: ClassVar[str] = "RESUME_IN_USE"

    def __init__(self) -> None:
        super().__init__("A search profile uses this CV, so it was not deleted.")


class InvalidSearchProfileError(JobHelperError):
    """The search profile breaks a rule, or names a CV that does not exist."""

    kind: ClassVar[str] = "VALIDATION"
    code: ClassVar[str] = "INVALID_SEARCH_PROFILE"

    def __init__(self, details: list[ErrorDetail]) -> None:
        super().__init__("The search profile is not valid.", details)


class SearchProfileNotFoundError(JobHelperError):
    """There is no search profile with that id."""

    kind: ClassVar[str] = "NOT_FOUND"
    code: ClassVar[str] = "SEARCH_PROFILE_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("There is no search profile with that id.")


class SearchProfileNameTakenError(JobHelperError):
    """Another search profile has the same name."""

    kind: ClassVar[str] = "CONFLICT"
    code: ClassVar[str] = "SEARCH_PROFILE_NAME_TAKEN"

    def __init__(self) -> None:
        super().__init__(
            "Another search profile already has that name.",
            [ErrorDetail(field="name", message="choose a different name")],
        )


class SearchProfileChangedError(JobHelperError):
    """The search profile was edited after the version this edit started from."""

    kind: ClassVar[str] = "CONFLICT"
    code: ClassVar[str] = "SEARCH_PROFILE_CHANGED"

    def __init__(self) -> None:
        super().__init__(
            "The search profile changed since you opened it. Read it again before you try again.",
            [ErrorDetail(field="version", message="it is not the current version")],
        )


class OfferNotFoundError(JobHelperError):
    """There is no saved offer with that id."""

    kind: ClassVar[str] = "NOT_FOUND"
    code: ClassVar[str] = "OFFER_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("There is no saved offer with that id.")


class OfferSourceUnavailableError(JobHelperError):
    """A job source could not be read.

    It names only the source and the reason, never the search terms, the address or the answer.
    """

    kind: ClassVar[str] = "UNAVAILABLE"
    code: ClassVar[str] = "OFFER_SOURCE_UNAVAILABLE"

    def __init__(
        self,
        source: str,
        reason: Literal["no_answer", "rate_limited", "bad_answer"],
        retry_at: datetime | None = None,
    ) -> None:
        self.source = source
        self.reason = reason
        # With `rate_limited`: when the source said it can be asked again, in UTC.
        self.retry_at = retry_at
        super().__init__(
            f"The job source {source} could not be read: {reason}",
            [ErrorDetail(field="source", message=reason, value=source)],
        )


class SearchAlreadyRunningError(JobHelperError):
    """Only one search runs at a time."""

    kind: ClassVar[str] = "CONFLICT"
    code: ClassVar[str] = "SEARCH_ALREADY_RUNNING"

    def __init__(self) -> None:
        super().__init__("A search is already running. Wait until it ends.")


class SearchTooSoonError(JobHelperError):
    """No source can be asked yet: each was read to its end a short time ago, or asked to wait.

    `available_at` is the first moment one of them can be asked, in UTC.
    """

    kind: ClassVar[str] = "CONFLICT"
    code: ClassVar[str] = "SEARCH_TOO_SOON"

    def __init__(self, available_at: datetime) -> None:
        self.available_at = available_at
        time = available_at.isoformat()
        super().__init__(
            f"This profile can be searched again from {time}.",
            [ErrorDetail(field="available_at", message=time)],
        )


class SearchNotFoundError(JobHelperError):
    """There is no such search."""

    kind: ClassVar[str] = "NOT_FOUND"
    code: ClassVar[str] = "SEARCH_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("There is no such search.")
