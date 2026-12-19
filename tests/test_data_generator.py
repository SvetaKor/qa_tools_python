import json

import pytest

from data_generator import generate_test_data, _main


SCHEMA = {
    "player_id": {"type": "uuid"},
    "username": {"type": "string", "min_len": 5, "max_len": 10},
    "level": {"type": "integer", "min": 1, "max": 100},
    "is_active": {"type": "boolean"},
}


def test_deterministic_with_seed(tmp_path):
    a = generate_test_data(SCHEMA, 5, str(tmp_path / "a.json"), seed=42)
    b = generate_test_data(SCHEMA, 5, str(tmp_path / "b.json"), seed=42)
    assert a == b


def test_different_seed_differs(tmp_path):
    a = generate_test_data(SCHEMA, 5, str(tmp_path / "a.json"), seed=1)
    b = generate_test_data(SCHEMA, 5, str(tmp_path / "b.json"), seed=2)
    assert a != b


def test_count(tmp_path):
    records = generate_test_data(SCHEMA, 7, str(tmp_path / "r.json"), seed=0)
    assert len(records) == 7


def test_empty_count(tmp_path):
    records = generate_test_data(SCHEMA, 0, str(tmp_path / "r.json"), seed=0)
    assert records == []


def test_types_and_ranges(tmp_path):
    records = generate_test_data(SCHEMA, 20, str(tmp_path / "r.json"), seed=1)
    for r in records:
        assert isinstance(r["player_id"], str) and "-" in r["player_id"]
        assert 5 <= len(r["username"]) <= 10
        assert 1 <= r["level"] <= 100
        assert isinstance(r["is_active"], bool)


def test_writes_valid_json(tmp_path):
    out = tmp_path / "out.json"
    records = generate_test_data(SCHEMA, 3, str(out), seed=42)
    assert json.loads(out.read_text(encoding="utf-8")) == records


def test_creates_parent_dirs(tmp_path):
    out = tmp_path / "nested" / "dir" / "data.json"
    generate_test_data(SCHEMA, 1, str(out), seed=0)
    assert out.exists()


# --- CLI ---

def test_cli_ok(tmp_path, capsys):
    out = tmp_path / "out.json"
    rc = _main(["--count", "3", "--seed", "1", "--output", str(out)])
    assert rc == 0
    assert out.exists()
    assert "Сгенерировано 3" in capsys.readouterr().out


def test_cli_missing_schema_returns_1(tmp_path, capsys):
    rc = _main(["--count", "1", "--schema", str(tmp_path / "no.json")])
    assert rc == 1
    assert "не найден" in capsys.readouterr().err


def test_cli_invalid_schema_json_returns_1(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    rc = _main(["--schema", str(bad)])
    assert rc == 1
    assert "некорректный JSON" in capsys.readouterr().err

def test_cli_save_to_db_calls_repository(monkeypatch, tmp_path, capsys):
    import sys, types
    calls = []
    fake_db = types.SimpleNamespace(
        save_test_data=lambda records, tcid, generator_name=None: (
            calls.append((len(records), tcid, generator_name)) or 1
        ),
    )
    monkeypatch.setitem(sys.modules, "db", fake_db)

    out = tmp_path / "out.json"
    rc = _main([
        "--count", "2", "--seed", "1", "--output", str(out),
        "--save-to-db", "--test-case-id", "7",
    ])
    assert rc == 0
    assert calls == [(2, 7, "data_generator.py")]
    assert "Сохранено в test_data" in capsys.readouterr().out
    