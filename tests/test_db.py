"""
Интеграционные тесты слоя доступа к данным PostgreSQL.

Требования:
    - PostgreSQL развёрнута, применены db/schema.sql и db/seed.sql;
    - переменные окружения заданы.
"""
from __future__ import annotations

import uuid

import psycopg2
import pytest

from db import (
    db_connection,
    find_test_case_id,
    get_build,
    get_build_with_project,
    load_defects_for_build,
    load_run_results_by_build,
    load_test_data_by_name,
    save_test_data,
    update_build_status,
)

pytestmark = pytest.mark.db


def _insert_returning_id(cur, sql, params):
    cur.execute(sql, params)
    return cur.fetchone()[0]


@pytest.fixture
def db_env():
    """
    Создаёт изолированный набор данных в БД и удаляет его после теста.

    Возвращает dict с id и именами созданных сущностей.
    """
    suffix = uuid.uuid4().hex[:8]
    project_name = f"pytest_project_{suffix}"
    tc_a_name = f"TC-PYTEST-{suffix}-A"
    tc_b_name = f"TC-PYTEST-{suffix}-B"
    build_version = f"pytest-{suffix}"
    bug_name = f"PYTEST-BUG-{suffix}"

    try:
        with db_connection() as conn:
            pass
    except Exception as e:  # pragma: no cover
        pytest.skip(f"PostgreSQL недоступна: {e}")

    with db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO test_run_result (name) VALUES ('PASSED') "
            "ON CONFLICT (name) DO NOTHING"
        )
        cur.execute(
            "INSERT INTO test_run_result (name) VALUES ('FAILED') "
            "ON CONFLICT (name) DO NOTHING"
        )
        cur.execute(
            "INSERT INTO bug_status (name) VALUES ('OPEN') "
            "ON CONFLICT (name) DO NOTHING"
        )
        cur.execute(
            "INSERT INTO priority (name) VALUES ('HIGH') "
            "ON CONFLICT (name) DO NOTHING"
        )

        cur.execute("SELECT id FROM test_run_result WHERE name = 'PASSED'")
        passed_id = cur.fetchone()[0]
        cur.execute("SELECT id FROM test_run_result WHERE name = 'FAILED'")
        failed_id = cur.fetchone()[0]
        cur.execute("SELECT id FROM bug_status WHERE name = 'OPEN'")
        open_id = cur.fetchone()[0]
        cur.execute("SELECT id FROM priority WHERE name = 'HIGH'")
        high_id = cur.fetchone()[0]

        project_id = _insert_returning_id(
            cur,
            "INSERT INTO game_project (name) VALUES (%s) RETURNING id",
            (project_name,),
        )

        tc_a_id = _insert_returning_id(
            cur,
            "INSERT INTO test_case (game_project_id, name) "
            "VALUES (%s, %s) RETURNING id",
            (project_id, tc_a_name),
        )
        tc_b_id = _insert_returning_id(
            cur,
            "INSERT INTO test_case (game_project_id, name) "
            "VALUES (%s, %s) RETURNING id",
            (project_id, tc_b_name),
        )

        build_id = _insert_returning_id(
            cur,
            "INSERT INTO build "
            "(project_id, version, build_number, artifact_path, checksum, size_bytes) "
            "VALUES (%s, %s, 1, %s, %s, 1) RETURNING id",
            (project_id, build_version, "pytest/artifact.bin", "a" * 64),
        )

        run_a_id = _insert_returning_id(
            cur,
            "INSERT INTO test_run (test_case_id, build_id, result_id) "
            "VALUES (%s, %s, %s) RETURNING id",
            (tc_a_id, build_id, passed_id),
        )
        run_b_id = _insert_returning_id(
            cur,
            "INSERT INTO test_run (test_case_id, build_id, result_id) "
            "VALUES (%s, %s, %s) RETURNING id",
            (tc_b_id, build_id, failed_id),
        )

        bug_id = _insert_returning_id(
            cur,
            "INSERT INTO bug "
            "(name, description, steps_of_reproduction, "
            " status_id, priority_id, test_run_id) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (bug_name, "pytest bug", "1. step", open_id, high_id, run_b_id),
        )

    env = {
        "project_id": project_id,
        "project_name": project_name,
        "test_case_a_id": tc_a_id,
        "test_case_a_name": tc_a_name,
        "test_case_b_id": tc_b_id,
        "test_case_b_name": tc_b_name,
        "build_id": build_id,
        "run_a_id": run_a_id,
        "run_b_id": run_b_id,
        "bug_id": bug_id,
        "passed_id": passed_id,
        "failed_id": failed_id,
        "open_id": open_id,
        "high_id": high_id,
    }

    try:
        yield env
    finally:
        with db_connection() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM bug WHERE id = %s", (bug_id,))
            cur.execute("DELETE FROM game_project WHERE id = %s", (project_id,))


# ---------------------------------------------------------------------------
# Подключение
# ---------------------------------------------------------------------------

def test_connection_select_1():
    with db_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT 1")
        assert cur.fetchone()[0] == 1


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------

def test_get_build_returns_row(db_env):
    row = get_build(db_env["build_id"])
    assert row["id"] == db_env["build_id"]
    assert row["checksum"] == "a" * 64
    assert row["size_bytes"] == 1
    assert row["status"] == "CREATED"


def test_get_build_missing_raises_lookup():
    with pytest.raises(LookupError):
        get_build(999_999_999)


def test_get_build_with_project_returns_metadata(db_env):
    row = get_build_with_project(db_env["build_id"])
    assert row["project_name"] == db_env["project_name"]
    assert row["version"].startswith("pytest-")


def test_update_build_status(db_env):
    update_build_status(db_env["build_id"], "VERIFIED")
    assert get_build(db_env["build_id"])["status"] == "VERIFIED"


# ---------------------------------------------------------------------------
# test_data
# ---------------------------------------------------------------------------

def test_save_test_data_and_load_by_name(db_env):
    records = [{"username": "tester", "level": 5}]
    name = f"pytest_data_{db_env['build_id']}"
    data_id = save_test_data(
        records,
        test_case_id=db_env["test_case_a_id"],
        name=name,
        generator_name="pytest",
    )
    assert data_id > 0
    assert load_test_data_by_name(name) == records

    # Проверяем, что commit сработал
    with db_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT payload FROM test_data WHERE id = %s", (data_id,))
        row = cur.fetchone()
        assert row is not None
        assert row[0] == records


def test_save_test_data_invalid_test_case_raises(db_env):
    bad_test_case_id = -999_999
    with pytest.raises(psycopg2.Error):
        save_test_data(
            [{"x": 1}],
            test_case_id=bad_test_case_id,
            name=f"pytest_invalid_{db_env['build_id']}",
            generator_name="pytest",
        )
    # Убеждаемся, что rollback сработал
    with db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM test_data WHERE test_case_id = %s",
            (bad_test_case_id,),
        )
        assert cur.fetchone()[0] == 0


def test_load_test_data_by_name_missing_raises():
    with pytest.raises(LookupError):
        load_test_data_by_name(f"no_such_name_{uuid.uuid4().hex}")


# ---------------------------------------------------------------------------
# test_run / test_run_result / test_case
# ---------------------------------------------------------------------------

def test_load_run_results_by_build(db_env):
    results = load_run_results_by_build(db_env["build_id"])
    # Сортировка по tc.name: A < B
    assert results == [
        (db_env["test_case_a_name"], "PASSED"),
        (db_env["test_case_b_name"], "FAILED"),
    ]


def test_find_test_case_id(db_env):
    assert (
        find_test_case_id(db_env["project_name"], db_env["test_case_a_name"])
        == db_env["test_case_a_id"]
    )
    with pytest.raises(LookupError):
        find_test_case_id(db_env["project_name"], "NO-SUCH-TC")


# ---------------------------------------------------------------------------
# bug / priority
# ---------------------------------------------------------------------------

def test_load_defects_for_build(db_env):
    defects = load_defects_for_build(db_env["build_id"])
    assert defects == [{"bug_id": str(db_env["bug_id"]), "priority": "HIGH"}]
