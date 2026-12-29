"""Comando de terminal: ejecuta el día, adapta documentos y gestiona las ofertas guardadas."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from rich.console import Console
from rich.markdown import Markdown

from job_helper.bootstrap import (
    MarkAction,
    OfferState,
    SimilarOffersResult,
    TailorResult,
    check_environment,
    find_project_root,
    forget_old_data,
    list_offers,
    mark_offer,
    reopen_offer,
    run_daily,
    run_tailor,
    similar_offers,
)
from job_helper.presentation.job_ref import parse_job_ref
from job_helper.presentation.shortlist_view import (
    checks_markdown,
    discards_markdown,
    error_markdown,
    forget_markdown,
    mark_markdown,
    offers_markdown,
    reopen_markdown,
    shortlist_markdown,
    similar_markdown,
)
from job_helper.presentation.tailor_view import tailor_markdown
from job_helper.shared.errors import JobHelperError

SIMILAR_LIMIT_MIN = 1
SIMILAR_LIMIT_MAX = 50
SIMILAR_LIMIT_DEFAULT = 10

START_NOTICE = "Empieza el día: puede tardar varios minutos."


def _limit(value: str) -> int:
    """Tipo de argparse para `--limit`: un entero de 1 a 50."""
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"no es un entero: {value!r}") from None
    if not SIMILAR_LIMIT_MIN <= number <= SIMILAR_LIMIT_MAX:
        raise argparse.ArgumentTypeError(
            f"debe estar entre {SIMILAR_LIMIT_MIN} y {SIMILAR_LIMIT_MAX}: {number}"
        )
    return number


def build_parser() -> argparse.ArgumentParser:
    """Crea el parser: sin subcomando ejecuta el día; los demás son subcomandos manuales."""
    plain = argparse.ArgumentParser(add_help=False)
    plain.add_argument(
        "--plain",
        action="store_true",
        # SUPPRESS: sin él, el valor por defecto del subcomando (False) pisaría el
        # `--plain` dado antes del subcomando (`job-helper --plain list`).
        # Por eso `main` parte de `Namespace(plain=False)`.
        default=argparse.SUPPRESS,
        help="imprime el markdown tal cual, sin formato",
    )
    parser = argparse.ArgumentParser(
        prog="job-helper",
        description="Ejecuta la búsqueda diaria y muestra el top, el resumen y los descartes.",
        parents=[plain],
    )
    subparsers = parser.add_subparsers(dest="command")

    mark = subparsers.add_parser("mark", help="marca una oferta o la reabre", parents=[plain])
    mark.add_argument("action", choices=["applied", "rejected", "reopen"])
    mark.add_argument("ref", help="id de la oferta o URL de LinkedIn")

    listing = subparsers.add_parser("list", help="lista las ofertas del almacén", parents=[plain])
    listing.add_argument(
        "state",
        nargs="?",
        choices=["discarded", "scored", "applied", "rejected", "seen"],
        help="filtra por estado",
    )

    similar = subparsers.add_parser(
        "similar",
        help="lista las ofertas de la memoria más parecidas a una guardada",
        parents=[plain],
    )
    similar.add_argument("ref", help="id de la oferta o URL de LinkedIn")
    similar.add_argument(
        "--limit",
        type=_limit,
        default=SIMILAR_LIMIT_DEFAULT,
        help=f"cuántas ofertas lista, de {SIMILAR_LIMIT_MIN} a {SIMILAR_LIMIT_MAX} "
        f"(por defecto {SIMILAR_LIMIT_DEFAULT})",
    )
    forget = subparsers.add_parser(
        "forget",
        help="borra los datos de más de un año de data/",
        parents=[plain],
    )
    forget.add_argument(
        "--dry-run",
        action="store_true",
        help="cuenta lo que borraría sin borrar nada",
    )
    tailor = subparsers.add_parser(
        "tailor",
        help="adapta el CV o la carta a una oferta guardada",
        parents=[plain],
    )
    tailor.add_argument("ref", help="id de la oferta o URL de LinkedIn")
    tailor.add_argument(
        "--letter",
        action="store_true",
        help="genera también la carta de presentación",
    )
    tailor.add_argument(
        "--letter-only",
        action="store_true",
        help="genera solo la carta de presentación, sin el CV",
    )
    tailor.add_argument(
        "--force",
        action="store_true",
        help="reescribe los ficheros ya existentes",
    )
    return parser


def _show(console: Console | None, text: str) -> None:
    """Escribe un bloque: tal cual si no hay consola, renderizado con `rich` si la hay."""
    if console is None:
        print(text)
        print()
    else:
        console.print(Markdown(text))


def _mark(
    console: Console | None, root: Path, action: MarkAction | Literal["reopen"], ref: str
) -> int:
    """Marca o reabre una oferta, sin comprobar el entorno."""
    try:
        job_id = parse_job_ref(ref)
        if action == "reopen":
            text = reopen_markdown(reopen_offer(root, job_id))
        else:
            text = mark_markdown(mark_offer(root, action, job_id))
    except JobHelperError as error:
        _show(console, error_markdown(error))
        return 1
    _show(console, text)
    return 0


def _list(console: Console | None, root: Path, state: OfferState | None) -> int:
    """Lista las ofertas del almacén, sin comprobar el entorno."""
    try:
        records = list_offers(root, state)
    except JobHelperError as error:
        _show(console, error_markdown(error))
        return 1
    _show(console, offers_markdown(records))
    return 0


def _similar(console: Console | None, root: Path, ref: str, limit: int) -> int:
    """Lista las ofertas de la memoria parecidas a la dada, sin comprobar el entorno."""
    try:
        job_id = parse_job_ref(ref)
        result: SimilarOffersResult = similar_offers(root, job_id, limit)
    except JobHelperError as error:
        _show(console, error_markdown(error))
        return 1
    _show(console, similar_markdown(result))
    return 0


def _tailor(
    console: Console | None,
    root: Path,
    ref: str,
    letter: bool,
    letter_only: bool,
    force: bool,
) -> int:
    """Adapta los documentos a una oferta guardada, sin comprobar el entorno."""
    try:
        job_id = parse_job_ref(ref)
        result: TailorResult = run_tailor(
            root, job_id, letter=letter, letter_only=letter_only, force=force
        )
    except JobHelperError as error:
        _show(console, error_markdown(error))
        return 1
    _show(console, tailor_markdown(result))
    return 0


def _forget(console: Console | None, root: Path, dry_run: bool) -> int:
    """Olvida los datos viejos de `data/`, sin comprobar el entorno."""
    try:
        result = forget_old_data(root, dry_run=dry_run)
    except JobHelperError as error:
        _show(console, error_markdown(error))
        return 1
    _show(console, forget_markdown(result))
    return 1 if result.failed else 0


def main(argv: Sequence[str] | None = None) -> int:
    """Ejecuta el comando y devuelve el código de salida."""
    parser = build_parser()
    args = parser.parse_args(argv, namespace=argparse.Namespace(plain=False))
    if args.command == "tailor" and args.letter and args.letter_only:
        parser.error(
            "--letter y --letter-only no pueden ir juntos: --letter-only ya implica la carta"
        )
    plain = args.plain or not sys.stdout.isatty()
    console = None if plain else Console()

    root = find_project_root()
    if args.command == "mark":
        return _mark(console, root, args.action, args.ref)
    if args.command == "list":
        return _list(console, root, args.state)
    if args.command == "similar":
        return _similar(console, root, args.ref, args.limit)
    if args.command == "forget":
        return _forget(console, root, args.dry_run)
    if args.command == "tailor":
        return _tailor(console, root, args.ref, args.letter, args.letter_only, args.force)

    problems = check_environment(root)
    _show(console, checks_markdown(problems))
    if problems:
        return 1

    _show(console, START_NOTICE)
    sys.stdout.flush()
    try:
        result = run_daily(root)
    except JobHelperError as error:
        _show(console, error_markdown(error))
        return 1

    _show(console, shortlist_markdown(result))
    _show(console, discards_markdown(result))
    return 0
