import pytest

from log_parser import (
    detect_engine,
    parse_unity_line,
    parse_unreal_line,
    _fallback_parser,
    parse_log_file,
    _main,
)


# --- detect_engine ---

def test_detect_engine_unity(unity_log_file):
    assert detect_engine(str(unity_log_file)) == "unity"


def test_detect_engine_unreal(unreal_log_file):
    assert detect_engine(str(unreal_log_file)) == "unreal"


def test_detect_engine_unknown(empty_log_file):
    assert detect_engine(str(empty_log_file)) == "unknown"


# --- parse_unity_line ---

def test_unity_exception_no_ts():
    assert parse_unity_line("NullReferenceException: Boom") == (
        "ERROR", "NullReferenceException", "Boom",
    )


def test_unity_exception_with_ts():
    assert parse_unity_line(
        "[2026-10-23 12:00:01] NullReferenceException: Boom"
    ) == ("ERROR", "NullReferenceException", "Boom")


def test_unity_level_error():
    level, err_type, msg = parse_unity_line(
        "[2026-10-23 12:00:01] ERROR: Something failed: details"
    )
    assert level == "ERROR"
    assert err_type == "Something failed"
    assert msg == "Something failed: details"


def test_unity_level_warn():
    assert parse_unity_line("WARN: Message")[0] == "WARN"


def test_unity_level_info():
    assert parse_unity_line("INFO: Message")[0] == "INFO"


def test_unity_no_match():
    assert parse_unity_line("just some text") is None


# --- parse_unreal_line ---

def test_unreal_error():
    line = "[2026.10.23-12.00.01:123][  0]LogTemp: Error: Something went wrong"
    assert parse_unreal_line(line) == ("ERROR", "LogTemp", "Something went wrong")


def test_unreal_warning():
    line = "[2026.10.23-12.00.01:123][  0]LogTemp: Warning: Careful"
    assert parse_unreal_line(line)[0] == "WARN"


def test_unreal_display_info():
    line = "[2026.10.23-12.00.01:123][  0]LogNet: Display: Info"
    assert parse_unreal_line(line)[0] == "INFO"


def test_unreal_no_match():
    assert parse_unreal_line("random line") is None


# --- fallback ---

def test_fallback_prefers_unreal():
    line = "[2026.10.23-12.00.01:123][  0]LogTemp: Error: x"
    assert _fallback_parser(line)[1] == "LogTemp"


def test_fallback_uses_unity_when_unreal_does_not_match():
    assert _fallback_parser("NullReferenceException: Boom") == (
        "ERROR", "NullReferenceException", "Boom",
    )


# --- parse_log_file ---

def test_parse_log_file_unity(unity_log_file):
    errors, total = parse_log_file(str(unity_log_file))
    assert total == 3
    assert len(errors["NullReferenceException"]) == 2
    assert "Something failed" in errors


def test_parse_log_file_unreal(unreal_log_file):
    errors, total = parse_log_file(str(unreal_log_file))
    assert total == 2
    assert set(errors) == {"LogTemp", "LogGame"}
    assert len(errors["LogTemp"]) == 1
    assert len(errors["LogGame"]) == 1


def test_parse_log_file_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        parse_log_file(str(tmp_path / "no.log"))


def test_parse_log_file_skips_non_error(unity_log_file):
    errors, _ = parse_log_file(str(unity_log_file))
    all_messages = [m for msgs in errors.values() for m in msgs]
    assert not any("Just a warning" in m for m in all_messages)
    assert not any("All good" in m for m in all_messages)


# --- CLI ---

def test_cli_ok(unity_log_file, capsys):
    rc = _main([str(unity_log_file)])
    assert rc == 0
    assert "Всего ошибок: 3" in capsys.readouterr().out


def test_cli_missing_file_returns_1(tmp_path, capsys):
    rc = _main([str(tmp_path / "no.log")])
    assert rc == 1
    assert "не найден" in capsys.readouterr().err
    