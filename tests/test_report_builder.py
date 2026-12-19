import json

from report_builder import (
    count_results,
    count_defects_by_priority,
    calculate_pass_rate,
    generate_test_report,
    _main,
)


# --- count_results ---

def test_count_results_basic():
    runs = [
        {"test_case_id": "TC-1", "result": "PASSED"},
        {"test_case_id": "TC-2", "result": "PASSED"},
        {"test_case_id": "TC-3", "result": "FAILED"},
        {"test_case_id": "TC-4", "result": "BLOCKED"},
        {"test_case_id": "TC-5", "result": "SKIPPED"},
    ]
    assert count_results(runs) == {
        "passed": 2, "failed": 1, "blocked": 1, "skipped": 1, "other": 0,
    }


def test_count_results_unknown_to_other():
    c = count_results([{"test_case_id": "TC-1", "result": "WHATEVER"}])
    assert c["other"] == 1


def test_count_results_case_insensitive():
    c = count_results([
        {"test_case_id": "TC-1", "result": "passed"},
        {"test_case_id": "TC-2", "result": "PASSED"},
        {"test_case_id": "TC-3", "result": "  Passed  "},
    ])
    assert c["passed"] == 3


# --- count_defects_by_priority ---

def test_count_defects_basic():
    defects = [
        {"bug_id": "B-1", "priority": "HIGH"},
        {"bug_id": "B-2", "priority": "high"},
        {"bug_id": "B-3", "priority": "Medium"},
        {"bug_id": "B-4", "priority": "LOW"},
        {"bug_id": "B-5", "priority": "UNKNOWN"},
    ]
    assert count_defects_by_priority(defects) == {
        "Critical": 0, "High": 2, "Medium": 1, "Low": 1, "Unknown": 1,
    }


def test_count_defects_garbage_to_unknown():
    c = count_defects_by_priority([{"bug_id": "B-1", "priority": "garbage"}])
    assert c["Unknown"] == 1


# --- calculate_pass_rate ---

def test_pass_rate_normal():
    assert calculate_pass_rate(
        {"passed": 3, "failed": 1, "blocked": 0, "skipped": 0}
    ) == 75.0


def test_pass_rate_zero_denominator():
    assert calculate_pass_rate(
        {"passed": 0, "failed": 0, "blocked": 0, "skipped": 5}
    ) == 0.0


def test_pass_rate_skipped_not_in_denominator():
    assert calculate_pass_rate(
        {"passed": 1, "failed": 0, "blocked": 0, "skipped": 9}
    ) == 100.0


def test_pass_rate_rounding():
    assert calculate_pass_rate(
        {"passed": 2, "failed": 1, "blocked": 0, "skipped": 0}
    ) == 66.67


# --- generate_test_report ---

def test_report_structure():
    report = generate_test_report(
        runs=[
            {"test_case_id": "TC-1", "result": "PASSED"},
            {"test_case_id": "TC-2", "result": "FAILED"},
        ],
        defects=[
            {"bug_id": "B-1", "priority": "High"},
            {"bug_id": "B-2", "priority": "Low"},
        ],
        metadata={"project": "Game X"},
    )
    assert "generated_at" in report
    assert report["metadata"] == {"project": "Game X"}
    assert report["summary"]["total_test_runs"] == 2
    assert report["summary"]["by_result"]["passed"] == 1
    assert report["summary"]["pass_rate_percent"] == 50.0
    assert report["defects"]["total"] == 2
    assert report["defects"]["by_priority"]["High"] == 1
    assert report["details"]["failed_test_cases"] == ["TC-2"]
    assert report["details"]["high_priority_defects"] == ["B-1"]


# --- CLI ---

def test_cli_ok(prev_run_json, defects_json, tmp_path):
    out = tmp_path / "report.json"
    rc = _main([
        str(prev_run_json), str(defects_json),
        "--output", str(out),
        "--project", "Game X", "--build", "1.0.0",
    ])
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["metadata"]["project"] == "Game X"
    assert data["metadata"]["build"] == "1.0.0"


def test_cli_missing_file_returns_1(tmp_path, capsys):
    rc = _main([
        str(tmp_path / "no_runs.json"),
        str(tmp_path / "no_defects.json"),
    ])
    assert rc == 1
    assert "не найден" in capsys.readouterr().err


def test_cli_invalid_json_returns_1(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    good = tmp_path / "good.json"
    good.write_text("[]", encoding="utf-8")
    rc = _main([str(bad), str(good)])
    assert rc == 1
    assert "JSON" in capsys.readouterr().err
    