"""Comando de terminal: comprueba el entorno, ejecuta el día y muestra el resultado."""

import argparse
import sys
from collections.abc import Sequence

from rich.console import Console
from rich.markdown import Markdown

from job_helper.bootstrap import check_environment, find_project_root, run_daily
from job_helper.presentation.shortlist_view import (
    checks_markdown,
    discards_markdown,
    error_markdown,
    shortlist_markdown,
)
from job_helper.shared.errors import JobHelperError

START_NOTICE = "Empieza el día: puede tardar varios minutos."


def build_parser() -> argparse.ArgumentParser:
    """Crea el parser del comando, con `--plain` como único argumento."""
    parser = argparse.ArgumentParser(
        prog="job-helper",
        description="Ejecuta la búsqueda diaria y muestra el top, el resumen y los descartes.",
    )
    parser.add_argument(
        "--plain",
        action="store_true",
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


def main(argv: Sequence[str] | None = None) -> int:
    """Ejecuta el comando y devuelve el código de salida."""
    args = build_parser().parse_args(argv)
    plain = args.plain or not sys.stdout.isatty()
    console = None if plain else Console()

    root = find_project_root()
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
