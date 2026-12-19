import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


def run(script, *args):
    return subprocess.run(
        [sys.executable, str(REPO / script), *args],
        capture_output=True, text=True,
    )


def test_build_integrity_cli_ok(sample_build_file):
    path, size, sha = sample_build_file
    r = run("build_integrity.py", str(path), "--size", str(size), "--sha256", sha)
    assert r.returncode == 0
    assert "[OK]" in r.stdout


def test_build_integrity_cli_fail_returns_2(sample_build_file):
    path, size, _ = sample_build_file
    r = run("build_integrity.py", str(path), "--size", str(size), "--sha256", "0" * 64)
    assert r.returncode == 2


def test_log_parser_cli_missing_file(tmp_path):
    r = run("log_parser.py", str(tmp_path / "no.log"))
    assert r.returncode == 1
    assert "не найден" in r.stderr


def test_data_generator_cli_ok(tmp_path):
    out = tmp_path / "out.json"
    r = run("data_generator.py", "--count", "2", "--seed", "1", "--output", str(out))
    assert r.returncode == 0
    assert out.exists()


@pytest.mark.skipif(
    not (REPO / "sample.log").exists(),
    reason="нет демо-лога в корне проекта - добавьте sample.log для сквозного CLI-теста",
)
def test_log_parser_cli_smoke():
    r = run("log_parser.py", "sample.log")
    assert r.returncode == 0
    assert "Всего ошибок" in r.stdout
