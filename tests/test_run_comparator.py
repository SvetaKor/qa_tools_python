import json

import pytest

from run_comparator import (
    build_prev_map,
    compare_runs,
    load_results_from_json,
    save_diff_to_json,
    _main,
)


def test_build_prev_map_ok():
    assert build_prev_map([("TC-1", "PASSED"), ("TC-2", "FAILED")]) == {
        "TC-1": "PASSED", "TC-2": "FAILED",
    }


def test_build_prev_map_duplicate_keeps_first(capsys):
    m = build_prev_map([("TC-1", "PASSED"), ("TC-1", "FAILED")])
    assert m == {"TC-1": "PASSED"}
    assert "дубликат" in capsys.readouterr().err


def test_compare_runs_no_diff():
    assert compare_runs(
        [("TC-1", "PASSED"), ("TC-2", "PASSED")],
        [("TC-1", "PASSED"), ("TC-2", "PASSED")],
    ) == []


def test_compare_runs_regression():
    assert compare_runs(
        [("TC-1", "PASSED"), ("TC-2", "PASSED")],
        [("TC-1", "PASSED"), ("TC-2", "FAILED")],
    ) == [("TC-2", "PASSED", "FAILED")]


def test_compare_runs_new_case_not_in_diff():
    assert compare_runs(
        [("TC-1", "PASSED")],
        [("TC-1", "PASSED"), ("TC-NEW", "FAILED")],
    ) == []


def test_compare_runs_removed_case_not_in_diff():
    assert compare_runs(
        [("TC-1", "PASSED"), ("TC-2", "PASSED")],
        [("TC-1", "PASSED")],
    ) == []


def test_load_results_json_ok(prev_run_json):
    assert load_results_from_json(str(prev_run_json)) == [
        ("TC-001", "PASSED"),
        ("TC-002", "PASSED"),
        ("TC-003", "PASSED"),
    ]


def test_load_results_not_list(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"a": 1}', encoding="utf-8")
    with pytest.raises(ValueError, match="[Оо]жидался JSON-массив"):
        load_results_from_json(str(bad))


def test_load_results_missing_field(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('[{"test_case_id": "TC-1"}]', encoding="utf-8")
    with pytest.raises(ValueError, match="result"):
        load_results_from_json(str(bad))


def test_save_diff_roundtrip(tmp_path):
    diff = [("TC-2", "PASSED", "FAILED"), ("TC-3", "PASSED", "BLOCKED")]
    out = tmp_path / "diff.json"
    save_diff_to_json(diff, str(out))
    assert json.loads(out.read_text(encoding="utf-8")) == [
        {"test_case_id": "TC-2", "prev_result": "PASSED", "curr_result": "FAILED"},
        {"test_case_id": "TC-3", "prev_result": "PASSED", "curr_result": "BLOCKED"},
    ]


# --- CLI ---

def test_cli_ok(prev_run_json, curr_run_json, tmp_path):
    out = tmp_path / "diff.json"
    rc = _main([str(prev_run_json), str(curr_run_json), "--output", str(out)])
    assert rc == 0
    assert json.loads(out.read_text(encoding="utf-8")) == [
        {"test_case_id": "TC-002", "prev_result": "PASSED", "curr_result": "FAILED"},
    ]


def test_cli_missing_file_returns_1(tmp_path, capsys):
    rc = _main([str(tmp_path / "no1.json"), str(tmp_path / "no2.json")])
    assert rc == 1
    assert "не найден" in capsys.readouterr().err
    