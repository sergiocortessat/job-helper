"""Caso de uso: olvidar los datos más viejos que el plazo de conservación."""

from datetime import datetime, timedelta

from job_helper.application.forget_result import ForgetResult, StoreForget, StoreName
from job_helper.application.ports import (
    OfferStateStore,
    RunLog,
    SemanticMemory,
    ShortlistWriter,
    TailoredDocuments,
)
from job_helper.shared.errors import JobHelperError

FORGET_KEEP_DAYS = 365


def forget_old_data(
    now: datetime,
    *,
    offers: OfferStateStore,
    memory: SemanticMemory,
    shortlists: ShortlistWriter,
    runs: RunLog,
    tailored: TailoredDocuments,
    keep_days: int = FORGET_KEEP_DAYS,
    dry_run: bool = False,
) -> ForgetResult:
    """Olvida lo anterior a `now - keep_days` en cada almacén, o solo lo cuenta con `dry_run`.

    Un `JobHelperError` de un almacén se guarda en su resultado y no impide los demás.
    Cualquier otra excepción se propaga.
    """
    cutoff = now - timedelta(days=keep_days)
    targets: tuple[
        tuple[
            StoreName,
            OfferStateStore | SemanticMemory | ShortlistWriter | RunLog | TailoredDocuments,
        ],
        ...,
    ] = (
        ("offers", offers),
        ("memory", memory),
        ("shortlists", shortlists),
        ("runs", runs),
        ("tailored", tailored),
    )
    results: list[StoreForget] = []
    for name, store in targets:
        try:
            count = store.forget_before(cutoff, dry_run=dry_run)
        except JobHelperError as error:
            message = str(error.args[0]) if error.args else ""
            results.append(StoreForget(name, None, error.code, message))
        else:
            results.append(StoreForget(name, count))
    return ForgetResult(cutoff, dry_run, tuple(results))
