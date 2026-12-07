"""Comando de terminal: ejecuta el día, marca ofertas y las lista."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import cast

from rich.console import Console
from rich.markdown import Markdown

from job_helper.bootstrap import (
    MarkAction,
    MarkResult,
    ReopenResult,
    check_environment,
    find_project_root,
    list_offers,
    mark_offer,
    parse_job_ref,
    run_daily,
)
from job_helper.presentation.shortlist_view import (
    checks_markdown,
    discards_markdown,
    error_markdown,
    mark_markdown,
    offers_markdown,
    reopen_markdown,
    shortlist_markdown,
)
from job_helper.shared.errors import JobHelperError

START_NOTICE = "Empieza el día: puede tardar varios minutos."


def build_parser() -> argparse.ArgumentParser:
    """Crea el parser: sin subcomando ejecuta el día; `mark` y `list` usan el almacén de ofertas."""
    parser = argparse.ArgumentParser(
        prog="job-helper",
        description="Ejecuta la búsqueda diaria y muestra el top, el resumen y los descartes.",
    )
    parser.add_argument(
        "--plain",
        action="store_true",
        help="imprime el markdown tal cual, sin formato",
    )
    subparsers = parser.add_subparsers(dest="command")

    mark = subparsers.add_parser("mark", help="marca una oferta o la reabre")
    mark.add_argument("action", choices=["applied", "rejected", "reopen"])
    mark.add_argument("ref", help="id de la oferta o URL de LinkedIn")
    mark.add_argument(
        "--plain",
        action="store_true",
        default=argparse.SUPPRESS,
        help="imprime el markdown tal cual, sin formato",
    )

    listing = subparsers.add_parser("list", help="lista las ofertas del almacén")
    listing.add_argument(
        "state",
        nargs="?",
        choices=["discarded", "scored", "applied", "rejected", "seen"],
        help="filtra por estado",
    )
    listing.add_argument(
        "--plain",
        action="store_true",
        default=argparse.SUPPRESS,
        help="imprime el markdown tal cual, sin formato",
    )
    return parser


def _show(console: Console | None, text: str) -> None:
    """Escribe un bloque: tal cual si no hay consola, renderizado con `rich` si la hay."""
    if console is None:
        print(text)
        print()
    else:
        console.print(Markdown(text))


def _mark(console: Console | None, root: Path, action: str, ref: str) -> int:
    """Marca o reabre una oferta, sin comprobar el entorno."""
    try:
        outcome = mark_offer(root, cast(MarkAction, action), ref)
    except JobHelperError as error:
        _show(console, error_markdown(error))
        return 1
    if action == "reopen":
        _show(console, reopen_markdown(parse_job_ref(ref), cast(ReopenResult, outcome)))
    else:
        _show(console, mark_markdown(cast(MarkResult, outcome)))
    return 0


def _list(console: Console | None, root: Path, state: str | None) -> int:
    """Lista las ofertas del almacén, sin comprobar el entorno."""
    try:
        records = list_offers(root, state)  # type: ignore[arg-type]
    except JobHelperError as error:
        _show(console, error_markdown(error))
        return 1
    _show(console, offers_markdown(records))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Ejecuta el comando y devuelve el código de salida."""
    args = build_parser().parse_args(argv)
    plain = args.plain or not sys.stdout.isatty()
    console = None if plain else Console()

    root = find_project_root()
    if args.command == "mark":
        return _mark(console, root, args.action, args.ref)
    if args.command == "list":
        return _list(console, root, args.state)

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
