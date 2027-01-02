import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.script import ScriptDirectory
from database_guard import TEST_DATABASE, read_test_database_url
from sqlalchemy import make_url

from job_helper import bootstrap
from job_helper.infrastructure.database import connection as database_connection
from job_helper.shared.errors import DatabaseNotConfiguredError

BACKEND = Path(__file__).resolve().parents[3]


def _forbidden(name: str) -> Callable[..., None]:
    def fake(*args: object, **kwargs: object) -> None:
        raise AssertionError(f"{name} was called: the migrations read .env or connected")

    return fake


@pytest.fixture
def no_env_and_no_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail the test if the migrations read `.env` or open a connection of their own."""
    monkeypatch.setattr(bootstrap, "load_database_url", _forbidden("load_database_url"))
    monkeypatch.setattr(
        database_connection, "create_database_engine", _forbidden("create_database_engine")
    )


def test_migrations_match_the_tables_in_the_code(alembic_connection, alembic_config):
    command.check(alembic_config)


@pytest.mark.parametrize(
    "run",
    [
        lambda config: command.upgrade(config, "head"),
        lambda config: command.downgrade(config, "base"),
        lambda config: command.check(config),
        lambda config: command.current(config),
    ],
    ids=["upgrade", "downgrade", "check", "current"],
)
def test_call_from_code_without_connection_is_refused(
    run, alembic_config, no_env_and_no_connection
):
    assert "connection" not in alembic_config.attributes

    with pytest.raises(DatabaseNotConfiguredError, match="connection"):
        run(alembic_config)


def test_call_from_code_with_a_connection_never_reads_env(
    alembic_connection, alembic_config, no_env_and_no_connection
):
    command.check(alembic_config)


@pytest.fixture
def terminal_copy(tmp_path: Path) -> Iterator[Path]:
    """A copy of `alembic.ini` and `migrations/` in a folder with no `.env`."""
    shutil.copy(BACKEND / "alembic.ini", tmp_path / "alembic.ini")
    shutil.copytree(
        BACKEND / "migrations",
        tmp_path / "migrations",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    assert not (tmp_path / ".env").exists()
    yield tmp_path


def test_command_from_a_terminal_works(terminal_copy, alembic_config):
    url = read_test_database_url(os.environ)
    assert make_url(url).database == TEST_DATABASE
    head = ScriptDirectory.from_config(alembic_config).get_current_head()
    environment = {**os.environ, "DATABASE_URL": url}

    for arguments in (["upgrade", "head"], ["current"]):
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", str(terminal_copy / "alembic.ini"), *arguments],
            cwd=terminal_copy,
            env=environment,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        assert result.returncode == 0, result.stderr

    assert head in result.stdout
