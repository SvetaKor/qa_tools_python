import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture
def sample_build_file(tmp_path: Path):
    """Файл-артефакт с известным содержимым, размером и SHA-256."""
    content = b"Hello, build artifact!\n"
    path = tmp_path / "build.bin"
    path.write_bytes(content)
    return path, len(content), hashlib.sha256(content).hexdigest()


@pytest.fixture
def unity_log_file(tmp_path: Path) -> Path:
    content = (
        "[2026-10-23 12:00:01] NullReferenceException: Object reference not set\n"
        "[2026-10-23 12:00:02] NullReferenceException: Another one\n"
        "[2026-10-23 12:00:03] ERROR: Something failed: details\n"
        "[2026-10-23 12:00:04] WARN: Just a warning\n"
        "[2026-10-23 12:00:05] INFO: All good\n"
    )
    p = tmp_path / "unity.log"
    p.write_text(content, encoding="utf-8")
    return p


@pytest.fixture
def unreal_log_file(tmp_path: Path) -> Path:
    content = (
        "[2026.10.23-12.00.01:123][  0]LogTemp: Error: First issue\n"
        "[2026.10.23-12.00.02:123][  0]LogTemp: Warning: Careful\n"
        "[2026.10.23-12.00.03:123][  0]LogGame: Error: Game error\n"
        "[2026.10.23-12.00.04:123][  0]LogNet: Display: Info line\n"
    )
    p = tmp_path / "unreal.log"
    p.write_text(content, encoding="utf-8")
    return p


@pytest.fixture
def empty_log_file(tmp_path: Path) -> Path:
    p = tmp_path / "empty.log"
    p.write_text("", encoding="utf-8")
    return p


@pytest.fixture
def prev_run_json(tmp_path: Path) -> Path:
    data = [
        {"test_case_id": "TC-001", "result": "PASSED"},
        {"test_case_id": "TC-002", "result": "PASSED"},
        {"test_case_id": "TC-003", "result": "PASSED"},
    ]
    p = tmp_path / "prev.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


@pytest.fixture
def curr_run_json(tmp_path: Path) -> Path:
    data = [
        {"test_case_id": "TC-001", "result": "PASSED"},
        {"test_case_id": "TC-002", "result": "FAILED"},
        {"test_case_id": "TC-003", "result": "PASSED"},
    ]
    p = tmp_path / "curr.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


@pytest.fixture
def defects_json(tmp_path: Path) -> Path:
    data = [
        {"bug_id": "BUG-1", "priority": "HIGH"},
        {"bug_id": "BUG-2", "priority": "Medium"},
        {"bug_id": "BUG-3", "priority": "Low"},
    ]
    p = tmp_path / "defects.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p
