"""Raíz de composición: crea las dependencias concretas y ejecuta el día."""

import os
import random
import time
import warnings
from collections.abc import Callable, Mapping, MutableMapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Literal
from uuid import uuid4

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

from job_helper.application import check_health as check_health_use_case
from job_helper.application import find_similar_offers as find_similar_offers_use_case
from job_helper.application import forget_old_data as forget_use_case
from job_helper.application import list_offers as list_offers_use_case
from job_helper.application import mark_offer as mark_offer_use_case
from job_helper.application import reopen_offer as reopen_offer_use_case
from job_helper.application import tailor_documents as tailor_use_case
from job_helper.application.daily_result import DailyResult
from job_helper.application.forget_result import ForgetResult
from job_helper.application.offer_results import (
    MarkResult,
    OfferSummary,
    ReopenResult,
    SimilarOffersResult,
)
from job_helper.application.offers import list_profile_offers as list_profile_offers_use_case
from job_helper.application.offers import load_offer as load_offer_use_case
from job_helper.application.offers import mark_offer as mark_saved_offer_use_case
from job_helper.application.offers import mark_offers as mark_offers_use_case
from job_helper.application.ports import OfferFetcher, SearchRunner
from job_helper.application.profiles import delete_search_profile as delete_profile_use_case
from job_helper.application.profiles import list_search_profiles as list_profiles_use_case
from job_helper.application.profiles import load_search_profile as load_profile_use_case
from job_helper.application.profiles import revise_search_profile as revise_profile_use_case
from job_helper.application.profiles import save_search_profile as save_profile_use_case
from job_helper.application.resumes import delete_resume as delete_resume_use_case
from job_helper.application.resumes import list_resumes as list_resumes_use_case
from job_helper.application.resumes import load_resume as load_resume_use_case
from job_helper.application.resumes import preview_resume_import as preview_import_use_case
from job_helper.application.resumes import revise_resume as revise_resume_use_case
from job_helper.application.resumes import save_resume as save_resume_use_case
from job_helper.application.search import load_last_search as load_last_search_use_case
from job_helper.application.search import load_search as load_search_use_case
from job_helper.application.search import start_search as start_search_use_case
from job_helper.application.tailor_result import TailorResult
from job_helper.domain.models import OfferState
from job_helper.infrastructure import ollama_provider
from job_helper.infrastructure.config_files import (
    load_cover_letter_template,
    load_criteria,
    load_cv_template,
    load_master_cv,
    load_profile,
)
from job_helper.infrastructure.daily_graph import run_daily_graph
from job_helper.infrastructure.database.connection import PostgresProbe, create_database_engine
from job_helper.infrastructure.database.offers import PostgresOfferStore
from job_helper.infrastructure.database.resumes import PostgresResumeStore
from job_helper.infrastructure.database.search_profiles import PostgresSearchProfileStore
from job_helper.infrastructure.database.search_runs import PostgresSearchRunStore
from job_helper.infrastructure.linkedin.pacing import HumanPacer
from job_helper.infrastructure.linkedin.session import connect
from job_helper.infrastructure.linkedin.source import LinkedInJobSource
from job_helper.infrastructure.model_provider import ModelProvider
from job_helper.infrastructure.model_scorer import ModelScorer
from job_helper.infrastructure.model_tailor import ModelTailor
from job_helper.infrastructure.offer_state_store import (
    OfferStateStoreAdapter,
)
from job_helper.infrastructure.ollama_provider import OllamaProvider
from job_helper.infrastructure.provider_registry import create_provider
from job_helper.infrastructure.run_files import FileRunBlock, JsonlRunLog, RunBlockInfo
from job_helper.infrastructure.search_thread import SearchThread
from job_helper.infrastructure.semantic_memory import EMBEDDING_MODEL, Mem0SemanticMemory
from job_helper.infrastructure.shortlist_files import MarkdownShortlistWriter
from job_helper.infrastructure.sources.himalayas import HimalayasFetcher
from job_helper.infrastructure.sources.jobicy import JobicyFetcher
from job_helper.infrastructure.tailored_files import FileTailoredDocuments
from job_helper.presentation.api.services import (
    ApiServices,
    OfferServices,
    ProfileServices,
    ResumeServices,
    SearchServices,
)
from job_helper.shared.errors import (
    ConfigNotFoundError,
    DatabaseNotConfiguredError,
    InvalidCriteriaError,
    RunBlockedError,
    ScorerUnavailableError,
    UnknownModelProviderError,
)

MarkAction = Literal["applied", "rejected"]

TRACING_PLACEHOLDER = "<your-api-key>"
_TRACING_VAR = "LANGSMITH_TRACING"
_API_KEY_VAR = "LANGSMITH_API_KEY"

_DEFAULT_CHROME_CDP_URL = "http://127.0.0.1:9222"

_MEM0_DIR = Path("data") / "mem0"
_RUN_BLOCK_FILE = Path("data") / "run-block"


@dataclass(frozen=True)
class Settings:
    """Ajustes que vienen del entorno."""

    ollama_base_url: str
    ollama_model: str
    chrome_cdp_url: str


def find_project_root(start: Path | None = None) -> Path:
    """Devuelve la primera carpeta, desde `start` hacia arriba, que contiene `pyproject.toml`."""
    origin = (start if start is not None else Path.cwd()).resolve()
    for folder in (origin, *origin.parents):
        if (folder / "pyproject.toml").is_file():
            return folder
    raise FileNotFoundError(f"No se encontró pyproject.toml desde {origin} hacia arriba")


def load_settings(root: Path) -> Settings:
    """Carga `root/.env` sin pisar variables ya definidas y lee los ajustes del entorno."""
    load_dotenv(root / ".env", override=False)
    ollama = OllamaProvider.from_env(os.environ)
    return Settings(
        ollama_base_url=ollama.base_url,
        ollama_model=ollama.model,
        chrome_cdp_url=os.environ.get("CHROME_CDP_URL") or _DEFAULT_CHROME_CDP_URL,
    )


def load_database_url(root: Path) -> str:
    """Read `DATABASE_URL` from the environment or `root/.env`. Only the API needs it."""
    load_dotenv(root / ".env", override=False)
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise DatabaseNotConfiguredError("add it to backend/.env")
    return database_url


def create_offer_fetchers() -> dict[str, OfferFetcher]:
    """The real job sources, by name. Creating them sends no request."""
    return {"jobicy": JobicyFetcher(), "himalayas": HimalayasFetcher()}


def create_api_services(
    database_url: str,
    *,
    fetchers: Mapping[str, OfferFetcher] | None = None,
    search_runner: SearchRunner | None = None,
) -> ApiServices:
    """Connect the use cases of the API with Postgres.

    Without `fetchers`, searches ask the real sources: tests give their own.
    """
    engine = create_database_engine(database_url)
    profiles = PostgresSearchProfileStore(engine)
    offers = PostgresOfferStore(engine)
    return ApiServices(
        check_health=partial(check_health_use_case.check_health, PostgresProbe(engine)),
        resumes=_create_resume_services(PostgresResumeStore(engine)),
        profiles=_create_profile_services(profiles),
        offers=_create_offer_services(offers, profiles),
        searches=_create_search_services(
            PostgresSearchRunStore(engine),
            profiles,
            offers,
            fetchers=fetchers if fetchers is not None else create_offer_fetchers(),
            runner=search_runner if search_runner is not None else SearchThread(),
        ),
    )


def _create_resume_services(store: PostgresResumeStore) -> ResumeServices:
    return ResumeServices(
        preview_import=preview_import_use_case.preview_resume_import,
        save=partial(
            save_resume_use_case.save_resume, store, resume_id=uuid4, item_id=_item_id, now=_now
        ),
        list=partial(list_resumes_use_case.list_resumes, store),
        load=partial(load_resume_use_case.load_resume, store),
        revise=partial(revise_resume_use_case.revise_resume, store, item_id=_item_id, now=_now),
        delete=partial(delete_resume_use_case.delete_resume, store),
    )


def _create_profile_services(store: PostgresSearchProfileStore) -> ProfileServices:
    return ProfileServices(
        save=partial(save_profile_use_case.save_search_profile, store, profile_id=uuid4, now=_now),
        list=partial(list_profiles_use_case.list_search_profiles, store),
        load=partial(load_profile_use_case.load_search_profile, store),
        revise=partial(revise_profile_use_case.revise_search_profile, store, now=_now),
        delete=partial(delete_profile_use_case.delete_search_profile, store),
    )


def _create_offer_services(
    store: PostgresOfferStore, profiles: PostgresSearchProfileStore
) -> OfferServices:
    return OfferServices(
        list=partial(list_profile_offers_use_case.list_profile_offers, profiles, store, now=_now),
        load=partial(load_offer_use_case.load_offer, store, profiles, now=_now),
        mark=partial(mark_saved_offer_use_case.mark_offer, store, now=_now),
        mark_many=partial(mark_offers_use_case.mark_offers, store, now=_now),
    )


def _create_search_services(
    runs: PostgresSearchRunStore,
    profiles: PostgresSearchProfileStore,
    offers: PostgresOfferStore,
    *,
    fetchers: Mapping[str, OfferFetcher],
    runner: SearchRunner,
) -> SearchServices:
    def interrupt_unfinished() -> None:
        runs.interrupt_running(_now())

    return SearchServices(
        start=partial(
            start_search_use_case.start_search,
            profiles,
            runs,
            offers,
            fetchers,
            runner,
            new_id=uuid4,
            now=_now,
        ),
        load=partial(load_search_use_case.load_search, runs),
        load_last=partial(load_last_search_use_case.load_last_search, profiles, runs),
        interrupt_unfinished=interrupt_unfinished,
        close=runner.close,
    )


def _item_id(kind: str) -> str:
    return f"{kind}-{uuid4().hex[:12]}"


def _now() -> datetime:
    return datetime.now(UTC)


def configure_tracing(environ: MutableMapping[str, str]) -> str | None:
    """Desactiva el trazado de LangSmith si no hay clave real y devuelve el aviso, o `None`."""
    if environ.get(_TRACING_VAR, "").strip().lower() != "true":
        return None
    key = environ.get(_API_KEY_VAR, "").strip()
    if key and key != TRACING_PLACEHOLDER:
        return None
    environ[_TRACING_VAR] = "false"
    return f"{_API_KEY_VAR} falta o no tiene un valor real: se desactiva {_TRACING_VAR}."


def _warn_data_recipient(provider: ModelProvider) -> None:
    """Avisa de que los datos salen de la máquina cuando el proveedor es remoto."""
    if provider.data_recipient is not None:
        warnings.warn(
            f"Los datos salen de esta máquina: se envían a {provider.data_recipient}.",
            UserWarning,
            stacklevel=3,
        )


def _run_block_problem(info: RunBlockInfo) -> str:
    detail = ""
    if info.signal is not None:
        detail += f" Señal: {info.signal}."
    if info.date is not None:
        detail += f" Fecha: {info.date}."
    return (
        "El día está bloqueado por data/run-block."
        f"{detail} Revisa LinkedIn a mano y borra data/run-block para seguir."
    )


def check_environment(root: Path) -> list[str]:
    """Devuelve los problemas de arranque; la lista vacía significa que todo está listo."""
    problems: list[str] = []
    blocked = FileRunBlock(root / _RUN_BLOCK_FILE).read()
    if blocked is not None:
        problems.append(_run_block_problem(blocked))
    if not (root / "config" / "profile.md").is_file():
        problems.append("Falta config/profile.md.")
    criteria_path = root / "config" / "criteria.yaml"
    if not criteria_path.is_file():
        problems.append("Falta config/criteria.yaml.")
    else:
        try:
            load_criteria(criteria_path)
        except InvalidCriteriaError as error:
            problems.append(f"config/criteria.yaml no es válido: {error}")
    settings = load_settings(root)
    try:
        provider = create_provider(os.environ)
    except UnknownModelProviderError as error:
        problems.append(str(error))
    else:
        scoring_reason = provider.check()
        if scoring_reason is not None:
            problems.append(
                str(ScorerUnavailableError(provider.base_url, provider.model, scoring_reason))
            )
    embedding_reason = ollama_provider.check_ollama(settings.ollama_base_url, EMBEDDING_MODEL)
    if embedding_reason is not None:
        problems.append(
            f"No se pudo comprobar el modelo de embeddings {EMBEDDING_MODEL} "
            f"en {settings.ollama_base_url}: {embedding_reason}"
        )
    return problems


def _open_memory(root: Path, settings: Settings) -> Mem0SemanticMemory:
    return Mem0SemanticMemory(root / _MEM0_DIR, settings.ollama_base_url, settings.ollama_model)


def open_offer_store(root: Path) -> OfferStateStoreAdapter:
    """Abre el almacén de estado de las ofertas, `data/offer-state.sqlite`."""
    return OfferStateStoreAdapter(root / "data" / "offer-state.sqlite")


def mark_offer(
    root: Path,
    action: MarkAction,
    job_id: str,
    at: datetime | None = None,
) -> MarkResult:
    """Marca una oferta como `applied` o `rejected` en el almacén y en la memoria.

    La memoria se crea sin abrirse hasta que se usa.
    """
    settings = load_settings(root)
    memory = _open_memory(root, settings)
    store = open_offer_store(root)
    try:
        when = at if at is not None else datetime.now().astimezone()
        return mark_offer_use_case.mark_offer(store, memory, job_id=job_id, state=action, at=when)
    finally:
        memory.close()
        store.close()


def reopen_offer(root: Path, job_id: str) -> ReopenResult:
    """Borra una oferta del almacén y de la memoria para que se abra y puntúe de nuevo.

    La memoria se crea sin abrirse hasta que se usa.
    """
    settings = load_settings(root)
    memory = _open_memory(root, settings)
    store = open_offer_store(root)
    try:
        return reopen_offer_use_case.reopen_offer(store, memory, job_id=job_id)
    finally:
        memory.close()
        store.close()


def list_offers(root: Path, state: OfferState | None = None) -> list[OfferSummary]:
    """Ofertas del almacén, filtradas por estado si se da, la más reciente primero."""
    store = open_offer_store(root)
    try:
        return list_offers_use_case.list_offers(store, state)
    finally:
        store.close()


def similar_offers(root: Path, job_id: str, limit: int = 10) -> SimilarOffersResult:
    """Ofertas guardadas en la memoria parecidas a la dada. No abre el almacén de estados."""
    settings = load_settings(root)
    memory = _open_memory(root, settings)
    try:
        return find_similar_offers_use_case.find_similar_offers(memory, job_id, limit=limit)
    finally:
        memory.close()


def forget_old_data(
    root: Path, *, dry_run: bool = False, now: datetime | None = None
) -> ForgetResult:
    """Olvida lo anterior al plazo de conservación en los cinco almacenes de `data/`.

    Con `dry_run` solo cuenta. La memoria se crea sin abrirse hasta que se usa.
    """
    settings = load_settings(root)
    memory = _open_memory(root, settings)
    store = open_offer_store(root)
    try:
        return forget_use_case.forget_old_data(
            now if now is not None else datetime.now().astimezone(),
            offers=store,
            memory=memory,
            shortlists=MarkdownShortlistWriter(root / "data" / "shortlists"),
            runs=JsonlRunLog(root / "data" / "runs.jsonl"),
            tailored=FileTailoredDocuments(root / "data" / "tailored"),
            dry_run=dry_run,
        )
    finally:
        memory.close()
        store.close()


def _restore_tracing(previous: str | None) -> None:
    """Deja `LANGSMITH_TRACING` como estaba: con su valor o sin la variable."""
    if previous is None:
        os.environ.pop(_TRACING_VAR, None)
    else:
        os.environ[_TRACING_VAR] = previous


def run_tailor(
    root: Path,
    job_id: str,
    *,
    letter: bool = False,
    letter_only: bool = False,
    force: bool = False,
    now: datetime | None = None,
) -> TailorResult:
    """Adapta a la oferta el CV y la carta, o solo la carta con `letter_only`, con las
    trazas apagadas.

    Comprueba el proveedor del modelo antes de generar y no abre Chrome.
    `LANGSMITH_TRACING` vuelve a su valor anterior al terminar, también si la generación
    falla.
    """
    settings = load_settings(root)
    provider = create_provider(os.environ)
    reason = provider.check()
    if reason is not None:
        raise ScorerUnavailableError(
            provider.base_url, provider.model, reason, action="adaptar los documentos"
        )
    _warn_data_recipient(provider)
    previous_tracing = os.environ.get(_TRACING_VAR)
    os.environ[_TRACING_VAR] = "false"
    memory = _open_memory(root, settings)
    store = open_offer_store(root)
    try:
        config = root / "config"
        master_text = load_master_cv(config / "master_cv.md")
        cv_template = load_cv_template(config / "cv_template.tex")
        letter_template = (
            load_cover_letter_template(config / "cover_letter_template.md")
            if letter or letter_only
            else None
        )
        model = ModelTailor(provider)
        documents = FileTailoredDocuments(root / "data" / "tailored")
        when = now if now is not None else datetime.now().astimezone()
        result = tailor_use_case.tailor_documents(
            store,
            memory,
            model,
            documents,
            job_id=job_id,
            master_text=master_text,
            cv_template=cv_template,
            letter_template=letter_template,
            generated_on=when.date(),
            letter=letter,
            letter_only=letter_only,
            force=force,
        )
        return replace(result, tracing_disabled=True)
    finally:
        try:
            memory.close()
            store.close()
            provider.release()
        finally:
            _restore_tracing(previous_tracing)


def run_in_worker[T](fn: Callable[[], T]) -> T:
    """Ejecuta `fn` en un hilo aparte y devuelve su resultado o relanza su excepción."""
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(fn).result()


def run_daily(root: Path | None = None) -> DailyResult:
    """Ensambla las dependencias y ejecuta la búsqueda del día."""
    root = root if root is not None else find_project_root()
    blocked = FileRunBlock(root / _RUN_BLOCK_FILE).read()
    if blocked is not None:
        raise RunBlockedError(blocked.signal or "unknown", already_blocked=True)
    settings = load_settings(root)
    provider = create_provider(os.environ)
    _warn_data_recipient(provider)
    notice = configure_tracing(os.environ)
    if notice is not None:
        warnings.warn(notice, UserWarning, stacklevel=2)
    criteria_path = root / "config" / "criteria.yaml"
    profile_path = root / "config" / "profile.md"
    try:
        criteria = load_criteria(criteria_path)
    except FileNotFoundError as error:
        raise ConfigNotFoundError(criteria_path) from error
    try:
        profile = load_profile(profile_path)
    except FileNotFoundError as error:
        raise ConfigNotFoundError(profile_path) from error
    store = open_offer_store(root)
    writer = MarkdownShortlistWriter(root / "data" / "shortlists")
    scorer = ModelScorer(provider)
    memory = _open_memory(root, settings)
    run_log = JsonlRunLog(root / "data" / "runs.jsonl")
    run_block = FileRunBlock(root / _RUN_BLOCK_FILE)
    run_at = datetime.now().astimezone()

    def work() -> DailyResult:
        with sync_playwright() as playwright:
            page = connect(playwright, settings.chrome_cdp_url)
            try:
                pacer = HumanPacer(criteria.pacing, random.Random(), time.sleep)
                source = LinkedInJobSource(page, pacer, criteria.limits)
                return run_daily_graph(
                    source=source,
                    store=store,
                    scorer=scorer,
                    writer=writer,
                    criteria=criteria,
                    profile=profile,
                    run_at=run_at,
                    run_log=run_log,
                    run_block=run_block,
                    memory=memory,
                    clock=lambda: datetime.now().astimezone(),
                )
            finally:
                page.close()

    try:
        return run_in_worker(work)
    finally:
        memory.close()
        store.close()
        provider.release()
