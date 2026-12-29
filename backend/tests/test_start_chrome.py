import os
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "start-chrome.sh"
CHROME_DEFAULT_PROFILE = Path("Library/Application Support/Google/Chrome")


def make_fake_chrome(directory: Path) -> tuple[Path, Path]:
    """Crea un ejecutable que escribe sus argumentos, uno por línea, en un fichero."""
    log = directory / "args.log"
    fake = directory / "fake-chrome"
    fake.write_text(f'#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "{log}"\n')
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    return fake, log


def run_script(env_overrides: dict[str, str], home: Path) -> subprocess.CompletedProcess:
    env = {"PATH": os.environ["PATH"], "HOME": str(home), **env_overrides}
    return subprocess.run(
        ["bash", str(SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def test_launches_with_cdp_and_dedicated_profile(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    fake, log = make_fake_chrome(tmp_path)

    result = run_script({"CHROME_BIN": str(fake)}, home)

    assert result.returncode == 0, result.stderr
    args = log.read_text().splitlines()
    assert "--remote-debugging-port=9222" in args
    user_data = [a for a in args if a.startswith("--user-data-dir=")]
    assert len(user_data) == 1
    profile = Path(user_data[0].removeprefix("--user-data-dir="))
    assert profile != home / CHROME_DEFAULT_PROFILE
    assert not profile.is_relative_to(home / CHROME_DEFAULT_PROFILE)
    assert not profile.is_relative_to(ROOT)


def test_uses_configured_profile_dir(tmp_path: Path) -> None:
    fake, log = make_fake_chrome(tmp_path)
    profile = tmp_path / "profile"

    result = run_script({"CHROME_BIN": str(fake), "CHROME_PROFILE_DIR": str(profile)}, tmp_path)

    assert result.returncode == 0, result.stderr
    assert f"--user-data-dir={profile}" in log.read_text().splitlines()


def test_fails_when_chrome_missing(tmp_path: Path) -> None:
    missing = tmp_path / "no-chrome"
    profile = tmp_path / "profile"

    result = run_script({"CHROME_BIN": str(missing), "CHROME_PROFILE_DIR": str(profile)}, tmp_path)

    assert result.returncode != 0
    assert str(missing) in result.stderr
    assert not profile.exists()


def test_fails_when_chrome_bin_is_directory(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    app_dir = tmp_path / "Google Chrome.app"
    app_dir.mkdir()
    profile = tmp_path / "profile"

    result = run_script({"CHROME_BIN": str(app_dir), "CHROME_PROFILE_DIR": str(profile)}, home)

    assert result.returncode == 1
    assert str(app_dir) in result.stderr
    assert not profile.exists()


def test_creates_profile_dir(tmp_path: Path) -> None:
    fake, log = make_fake_chrome(tmp_path)
    profile = tmp_path / "nested" / "profile"
    assert not profile.exists()

    result = run_script({"CHROME_BIN": str(fake), "CHROME_PROFILE_DIR": str(profile)}, tmp_path)

    assert result.returncode == 0, result.stderr
    assert profile.is_dir()
    assert log.exists()


def test_script_is_executable() -> None:
    assert os.access(SCRIPT, os.X_OK)
