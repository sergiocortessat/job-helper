"""Puertos de la aplicación: interfaces que implementa la infraestructura."""

from collections.abc import Callable, Iterator, Sequence
from contextlib import AbstractContextManager
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from job_helper.application.daily_result import DailyResult, SearchResult
from job_helper.application.forget_result import ForgetCount
from job_helper.application.offer_results import RelatedOffer
from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.application.offers.offer_content import OfferSummary
from job_helper.application.run_record import RunRecord
from job_helper.domain.criteria import Criteria, ResolvedSearch
from job_helper.domain.documents.drafts import CvDraft, LetterDraft
from job_helper.domain.documents.master import MasterCv
from job_helper.domain.models import JobPosting, OfferRecord, OfferState, SubScores
from job_helper.domain.offers.grouping import SavedAd
from job_helper.domain.offers.offer import Evaluation, Offer, OfferStatus
from job_helper.domain.profiles.search_profile import JobTitle, SearchAreas, SearchProfile
from job_helper.domain.resumes.resume import Resume
from job_helper.domain.search.duplicates import JoinedOffer
from job_helper.domain.search.run import SearchRun


class SeenStore(Protocol):
    """Almacén de ofertas ya vistas."""

    def is_seen(self, job_id: str) -> bool:
        """Indica si la oferta ya se registró."""
        ...

    def record(
        self,
        job_id: str,
        *,
        score: float | None,
        excluded_rule: str | None,
        seen_at: datetime,
        title: str | None = None,
        company: str | None = None,
        url: str | None = None,
    ) -> None:
        """Registra la oferta con su puntuación o la regla que la excluyó, y sus datos si se dan."""
        ...


class OfferStateStore(SeenStore, Protocol):
    """Almacén del estado de cada oferta: lo que ya se vio y lo que la persona marcó."""

    def get(self, job_id: str) -> OfferRecord | None:
        """Devuelve la oferta guardada, o `None` si no hay estado."""
        ...

    def mark(self, job_id: str, state: OfferState, marked_at: datetime) -> OfferRecord:
        """Guarda el estado y `marked_at` y conserva el resto de campos.

        Si la oferta no existe la crea con `first_seen` igual a `marked_at`.
        """
        ...

    def reopen(self, job_id: str) -> bool:
        """Borra la oferta. Devuelve `True` si había algo que borrar."""
        ...

    def list_offers(self, state: OfferState | None = None) -> list[OfferRecord]:
        """Todas las ofertas, o las de un estado, la más reciente primero."""
        ...

    def forget_before(self, cutoff: datetime, *, dry_run: bool) -> ForgetCount:
        """Cuenta las ofertas cuya fecha (`marked_at` o, si falta, `first_seen`) es anterior
        a `cutoff` y, si `dry_run` es `False`, las borra. Las de fecha ilegible se conservan.

        Lanza `DataStoreError` si falla el almacén.
        """
        ...


class SemanticMemory(Protocol):
    """Memoria semántica de ofertas puntuadas. Todas las operaciones lanzan
    `SemanticMemoryError` si falla el almacén."""

    def add(self, posting: JobPosting, state: OfferState, saved_at: datetime) -> None:
        """Guarda la oferta con su estado y la fecha."""
        ...

    def similar(
        self,
        posting: JobPosting,
        *,
        states: Sequence[OfferState],
        limit: int,
        threshold: float,
    ) -> list[RelatedOffer]:
        """Hasta `limit` ofertas de esos `states`, tal como las da la búsqueda.

        La propia oferta puede estar y el orden no está garantizado.
        """
        ...

    def similar_to(self, job_id: str, *, limit: int) -> list[RelatedOffer] | None:
        """Las `limit` ofertas guardadas más parecidas a la dada, de mayor a menor parecido.

        Parte del texto guardado de la oferta, sin umbral y de cualquier estado, y no incluye
        la propia. Devuelve `None` si la oferta no está en la memoria y lista vacía si está sola.
        """
        ...

    def load_text(self, job_id: str) -> str | None:
        """El recorte ya guardado (título, empresa y `description[:2000]`) o `None`.

        No calcula embeddings ni abre sesión. Lanza `SemanticMemoryError` si falla el almacén.
        """
        ...

    def set_state(self, job_id: str, state: OfferState) -> bool:
        """Cambia el estado de la oferta. Devuelve `False` si no está en la memoria."""
        ...

    def remove(self, job_id: str) -> bool:
        """Borra la oferta. Devuelve `False` si no estaba."""
        ...

    def close(self) -> None:
        """Libera los recursos de la memoria. Es idempotente y no lanza."""
        ...

    def forget_before(self, cutoff: datetime, *, dry_run: bool) -> ForgetCount:
        """Cuenta las memorias con `saved_at` anterior a `cutoff` y, si `dry_run` es `False`,
        las borra con su historial. Las de fecha ilegible se conservan.

        Lanza `SemanticMemoryError` si falla el almacén.
        """
        ...


class JobSource(Protocol):
    """Fuente de ofertas de empleo."""

    @property
    def visited_pages(self) -> tuple[str, ...]:
        """URLs visitadas en orden, sin query ni fragmento."""
        ...

    def search(self, search: ResolvedSearch) -> SearchResult:
        """Devuelve las tarjetas (hasta `limits.max_cards_per_search`), sus posiciones y avisos."""
        ...

    def open_job(self, posting: JobPosting) -> JobPosting:
        """Completa la oferta con su detalle. Cuenta contra `limits.max_jobs_opened`."""
        ...


class OfferFetcher(Protocol):
    """A job source that is read over its public API."""

    def fetch(
        self,
        job_titles: tuple[JobTitle, ...],
        areas: SearchAreas,
        done_steps: tuple[str, ...] = (),
    ) -> Iterator[OfferBatch]:
        """Yield one batch per answer read. Raise `OfferSourceUnavailableError` on failure.

        A source that is read in steps does not ask for the ones in `done_steps`, and says
        with a batch each time it finishes one.
        """
        ...


class Scorer(Protocol):
    """Puntúa una oferta con un modelo."""

    def score(self, posting: JobPosting, profile: str, criteria: Criteria) -> SubScores:
        """Devuelve las notas de la oferta."""
        ...


class ShortlistWriter(Protocol):
    """Guarda el resultado del día."""

    def write(self, result: DailyResult) -> None:
        """Escribe el resultado; la fecha y la hora salen de `result.run_at`."""
        ...

    def forget_before(self, cutoff: datetime, *, dry_run: bool) -> ForgetCount:
        """Cuenta las shortlists con fecha de nombre anterior al día de `cutoff` y, si
        `dry_run` es `False`, las borra. Los nombres que no son una fecha no se tocan.

        Lanza `DataStoreError` si falla el almacén.
        """
        ...


class RunLog(Protocol):
    """Registro de ejecuciones: una entrada por ejecución."""

    def append(self, record: RunRecord) -> None:
        """Añade la ejecución al registro."""
        ...

    def forget_before(self, cutoff: datetime, *, dry_run: bool) -> ForgetCount:
        """Cuenta las ejecuciones con `started_at` anterior a `cutoff` y, si `dry_run` es
        `False`, las borra. Las líneas de fecha ilegible se conservan.

        Lanza `DataStoreError` si falla el almacén.
        """
        ...


class TailorModel(Protocol):
    """Modelo que propone el contenido de los documentos adaptados."""

    def tailor_cv(self, offer_text: str, master: MasterCv) -> CvDraft:
        """Devuelve el análisis, el resumen, las habilidades y la selección de ids.

        Lanza `InvalidTailorResponseError` si la respuesta no cumple el esquema y
        `ScorerUnavailableError` si falla la llamada al modelo.
        """
        ...

    def tailor_letter(self, offer_text: str, master: MasterCv, draft: CvDraft) -> LetterDraft:
        """Devuelve párrafos con ids, con el análisis y la selección ya calculados.

        Lanza los mismos errores que `tailor_cv`.
        """
        ...


class TailoredDocuments(Protocol):
    """Almacén de los documentos generados en `data/tailored/`."""

    def write(
        self,
        *,
        job_id: str,
        generated_on: date,
        company: str,
        person: str,
        cv: str | None,
        letter: str | None,
        force: bool,
    ) -> tuple[str, ...]:
        """Escribe los documentos pedidos, con la fecha, la empresa y la persona en el
        nombre de los ficheros: el CV si `cv` no es `None` y la carta si `letter` no
        es `None`.

        Sin `force` conserva los ficheros existentes. Devuelve las rutas relativas
        escritas o conservadas. Lanza `DataStoreError` con `store="tailored"` si falla.
        """
        ...

    def existing(
        self, *, job_id: str, generated_on: date, company: str, person: str, cv: bool, letter: bool
    ) -> tuple[str, ...]:
        """Rutas relativas, marcadas como conservadas, de los ficheros pedidos que ya existen.

        Los pedidos son el CV si `cv` es `True` y la carta si `letter` es `True`.
        """
        ...

    def forget_before(self, cutoff: datetime, *, dry_run: bool) -> ForgetCount:
        """Cuenta los documentos con fecha de nombre anterior al día de `cutoff` y, si
        `dry_run` es `False`, los borra. Los nombres sin fecha legible se conservan.

        Lanza `DataStoreError` si falla el almacén.
        """
        ...


class RunBlock(Protocol):
    """Bloqueo que impide nuevas ejecuciones hasta que la persona lo quite."""

    def block(self, signal: str, at: datetime) -> None:
        """Marca el bloqueo con la señal de riesgo y la hora."""
        ...


class DatabaseProbe(Protocol):
    """Says whether the database answers."""

    def check(self) -> None:
        """Raise `DatabaseUnavailableError` if it does not."""
        ...


class ResumeStore(Protocol):
    """Saved CVs. Each call is one transaction."""

    def add(self, resume: Resume) -> None:
        """Save a new CV, or raise `ResumeNameTakenError`."""
        ...

    def load(self, resume_id: UUID) -> Resume | None:
        """Return the CV, or `None` if it does not exist."""
        ...

    def list(self) -> list[Resume]:
        """Return every CV, by name."""
        ...

    def replace(self, resume: Resume, *, expected_version: int) -> bool:
        """Save the CV if the stored version is still `expected_version`; say if it was."""
        ...

    def delete(self, resume_id: UUID, *, expected_version: int) -> bool:
        """Delete the CV if the stored version is still `expected_version`; say if it was.

        Raise `ResumeInUseError` if a search profile uses it.
        """
        ...


class SearchProfileStore(Protocol):
    """Saved search profiles. Each call is one transaction."""

    def add(self, profile: SearchProfile) -> None:
        """Save a new profile.

        Raise `SearchProfileNameTakenError`, or `InvalidSearchProfileError` if its CV
        does not exist.
        """
        ...

    def load(self, profile_id: UUID) -> SearchProfile | None:
        """Return the profile, or `None` if it does not exist."""
        ...

    def list(self) -> list[SearchProfile]:
        """Return every profile, by name."""
        ...

    def replace(self, profile: SearchProfile, *, expected_version: int) -> bool:
        """Save the profile if the stored version is still `expected_version`; say if it was.

        Raise the same errors as `add`.
        """
        ...

    def delete(self, profile_id: UUID, *, expected_version: int) -> bool:
        """Delete the profile if the stored version is still `expected_version`; say if it was."""
        ...


class OfferBatchWriter(Protocol):
    """The reads and writes of a search or a mark on the saved offers, in one transaction.

    An offer that is read here stays locked until the transaction ends, so a mark of the
    person waits for it and is not lost.
    """

    def lock_profile(self, profile_id: UUID) -> bool:
        """Keep the profile from being deleted, and say if it exists. It can be edited."""
        ...

    def find_copy(self, found: JoinedOffer) -> Offer | None:
        """Return the saved offer that is the same one, or `None`.

        It is searched by source and id first, and then by title and company.
        """
        ...

    def passed(self, offer_id: UUID, profile_id: UUID) -> bool | None:
        """Say what the evaluation of the profile says, or `None` without one."""
        ...

    def add(self, offer: Offer) -> None:
        """Save a new offer with its sources."""
        ...

    def save_evaluation(self, evaluation: Evaluation) -> None:
        """Save what a profile says about an offer, in place of what it said before."""
        ...

    def save_joined(self, offer: Offer) -> None:
        """Write the details of a saved offer and of its sources, and add its new ones.

        The status, its date and the date it was added are never written, and neither are
        the URLs of a saved source. A source that belongs to another offer stays as it is.
        """
        ...

    def load_new_offers(self, profile_id: UUID) -> list[Offer]:
        """Return the new offers that have an evaluation of the profile."""
        ...

    def load_company_ads(self, company: str, profile_id: UUID) -> list[SavedAd]:
        """Return the saved offers of a company, each with what the profile says of it.

        `company` is written as `duplicate_key` writes it.
        """
        ...

    def lock_offers(self, offer_ids: Sequence[UUID]) -> list[Offer]:
        """Return the offers that exist among these ids."""
        ...

    def set_status(self, offer_id: UUID, status: OfferStatus, *, at: datetime) -> None:
        """Set the status of an offer and its date."""
        ...


class OfferStore(Protocol):
    """Saved offers. Each call is one transaction."""

    def list_for_profile(self, profile_id: UUID, *, today: date) -> list[OfferSummary]:
        """Return every offer that is not new, and the new ones that passed this profile.

        A new offer whose closing date is before `today` is left out. The newest saved
        comes first.
        """
        ...

    def open_batch(self) -> AbstractContextManager[OfferBatchWriter]:
        """Open one transaction: everything is saved at the end, or nothing."""
        ...

    def load(self, offer_id: UUID) -> Offer | None:
        """Return the offer, or `None` if it does not exist."""
        ...

    def load_many(self, offer_ids: Sequence[UUID]) -> list[Offer]:
        """Return the offers that exist among these ids."""
        ...

    def mark(self, offer_id: UUID, status: OfferStatus, *, at: datetime) -> bool:
        """Set the status, dated `at` only if it changes. Say if there is such an offer."""
        ...

    def load_texts(self, offer_ids: Sequence[UUID]) -> dict[UUID, str | None]:
        """The text of each of these offers."""
        ...

    def mark_many(
        self,
        offer_ids: Sequence[UUID],
        status: OfferStatus,
        *,
        from_status: OfferStatus,
        at: datetime,
    ) -> list[UUID]:
        """Change to `status` the offers that are in `from_status`, and return their ids."""
        ...


class SearchRunStore(Protocol):
    """Saved searches. Each call is one transaction."""

    def add(self, run: SearchRun) -> None:
        """Save a new search.

        Raise `SearchAlreadyRunningError` if another one is running, or
        `SearchProfileNotFoundError` if its profile does not exist.
        """
        ...

    def load(self, search_id: UUID) -> SearchRun | None:
        """Return the search, or `None` if it does not exist."""
        ...

    def load_last(self, profile_id: UUID) -> SearchRun | None:
        """Return the search of the profile that started last, or `None`."""
        ...

    def load_retry_times(self, now: datetime) -> dict[str, datetime]:
        """For each source that has to wait, the latest time it asked for, after `now`.

        It looks at the searches of every profile.
        """
        ...

    def save_progress(self, run: SearchRun) -> bool:
        """Save the state, sources and counts of a search that is still stored as running.

        Say if it was. It is not when its profile was deleted.
        """
        ...

    def interrupt_running(self, at: datetime) -> None:
        """Mark every search left as running as interrupted at `at`."""
        ...


# What runs in the background. It receives a function that says whether it has to stop.
SearchWork = Callable[[Callable[[], bool]], None]


class SearchRunner(Protocol):
    """Runs one search at a time in the background."""

    def launch_search(self, prepare: Callable[[], SearchWork]) -> None:
        """Call `prepare` and start the work it returns.

        Raise `SearchAlreadyRunningError`, without calling it, while a search runs. What
        `prepare` raises comes out, and then nothing is started.
        """
        ...

    def close(self) -> None:
        """Ask the running search to stop, and wait for it only a little."""
        ...
