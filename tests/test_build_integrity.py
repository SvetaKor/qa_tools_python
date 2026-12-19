import sys
import types

from build_integrity import check_build_integrity, compute_sha256, _main


# --- compute_sha256 ---

def test_compute_sha256_empty(tmp_path):
    f = tmp_path / "empty"
    f.write_bytes(b"")
    assert compute_sha256(str(f)) == (
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    )


def test_compute_sha256_hello(tmp_path):
    f = tmp_path / "hello"
    f.write_bytes(b"hello")
    assert compute_sha256(str(f)) == (
        "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
    )


# --- check_build_integrity ---

def test_check_integrity_ok(sample_build_file):
    path, size, sha = sample_build_file
    ok, reason = check_build_integrity(str(path), size, sha)
    assert ok is True
    assert "пройдена" in reason


def test_check_integrity_size_mismatch(sample_build_file):
    path, size, sha = sample_build_file
    ok, reason = check_build_integrity(str(path), size + 1, sha)
    assert ok is False
    assert "неверный размер" in reason


def test_check_integrity_hash_mismatch(sample_build_file):
    path, size, _ = sample_build_file
    ok, reason = check_build_integrity(str(path), size, "0" * 64)
    assert ok is False
    assert "неверная контрольная сумма" in reason


def test_check_integrity_missing_file(tmp_path):
    ok, reason = check_build_integrity(str(tmp_path / "no.bin"), 0, "0" * 64)
    assert ok is False
    assert "не найден" in reason


def test_check_integrity_directory(tmp_path):
    ok, reason = check_build_integrity(str(tmp_path), 0, "0" * 64)
    assert ok is False
    assert "не является файлом" in reason


def test_check_integrity_accepts_uppercase_hash(sample_build_file):
    path, size, sha = sample_build_file
    ok, _ = check_build_integrity(str(path), size, sha.upper())
    assert ok is True


def test_check_integrity_strips_whitespace(sample_build_file):
    path, size, sha = sample_build_file
    ok, _ = check_build_integrity(str(path), size, f"  {sha}  \n")
    assert ok is True


# --- CLI ---

def test_cli_ok(sample_build_file, capsys):
    path, size, sha = sample_build_file
    rc = _main([str(path), "--size", str(size), "--sha256", sha])
    assert rc == 0
    assert "[OK]" in capsys.readouterr().out


def test_cli_fail_returns_2(sample_build_file, capsys):
    path, size, _ = sample_build_file
    rc = _main([str(path), "--size", str(size), "--sha256", "0" * 64])
    assert rc == 2
    assert "[FAIL]" in capsys.readouterr().out


def test_cli_missing_args_returns_1(sample_build_file, capsys):
    path, _, _ = sample_build_file
    rc = _main([str(path)])
    assert rc == 1
    assert "укажите --size" in capsys.readouterr().err


def test_cli_missing_file_returns_2(tmp_path, capsys):
    rc = _main([
        str(tmp_path / "no.bin"),
        "--size", "10",
        "--sha256", "0" * 64,
    ])
    assert rc == 2
    assert "файл не найден" in capsys.readouterr().out


# --- CLI + мок db ---

def test_cli_build_id_reads_from_db(monkeypatch, sample_build_file):
    path, size, sha = sample_build_file
    calls = []

    fake_db = types.SimpleNamespace(
        get_build=lambda bid: {
            "id": bid, "checksum": sha, "size_bytes": size,
            "artifact_path": str(path), "status": "CREATED",
        },
        update_build_status=lambda bid, status: calls.append((bid, status)),
    )
    monkeypatch.setitem(sys.modules, "db", fake_db)

    rc = _main([str(path), "--build-id", "1", "--update-status"])
    assert rc == 0
    assert calls == [(1, "VERIFIED")]


def test_cli_build_id_not_found(monkeypatch, tmp_path, capsys):
    def fake_get_build(bid):
        raise LookupError(f"build с id={bid} не найдена")

    fake_db = types.SimpleNamespace(
        get_build=fake_get_build,
        update_build_status=lambda *_: None,
    )
    monkeypatch.setitem(sys.modules, "db", fake_db)

    rc = _main([str(tmp_path / "x"), "--build-id", "999"])
    assert rc == 1
    assert "не найдена" in capsys.readouterr().err
    