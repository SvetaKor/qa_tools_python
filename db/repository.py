"""
Репозиторий операций чтения и записи в PostgreSQL.
Все SQL-запросы соответствуют физической модели данных.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Tuple

from psycopg2.extras import Json, RealDictCursor

from .connection import db_connection


# ---------------------------------------------------------------------------
# test_data
# ---------------------------------------------------------------------------

def save_test_data(
    records: List[Dict[str, Any]],
    test_case_id: int,
    name: str | None = None,
    generator_name: str = "data_generator.py",
) -> int:
    """Сохраняет сгенерированный набор записей в test_data (payload JSONB)."""
    payload_name = name or f"generated_{datetime.utcnow():%Y%m%d_%H%M%S}"
    with db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO test_data
                (test_case_id, name, data_type, format, payload,
                 source_type, is_generated, generator_name)
            VALUES (%s, %s, 'JSON', 'json', %s, 'GENERATED', TRUE, %s)
            RETURNING id
            """,
            (test_case_id, payload_name, Json(records), generator_name),
        )
        return cur.fetchone()[0]


def load_test_data_by_name(name: str) -> List[Dict[str, Any]]:
    """Возвращает payload тестовых данных по имени."""
    with db_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT payload FROM test_data WHERE name = %s", (name,))
        row = cur.fetchone()
        if not row or row[0] is None:
            raise LookupError(f"test_data с именем '{name}' не найдена")
        return row[0]


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------

def get_build(build_id: int) -> Dict[str, Any]:
    """Возвращает запись сборки: checksum, size_bytes, artifact_path, status."""
    with db_connection() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT id, checksum, size_bytes, artifact_path, status "
            "FROM build WHERE id = %s",
            (build_id,),
        )
        row = cur.fetchone()
        if not row:
            raise LookupError(f"build с id={build_id} не найдена")
        return dict(row)


def get_build_with_project(build_id: int) -> Dict[str, Any]:
    """Для метаданных отчёта."""
    with db_connection() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT b.id, b.version, b.build_number, b.checksum, b.size_bytes,
                   b.status, gp.name AS project_name
            FROM build b
            JOIN game_project gp ON gp.id = b.project_id
            WHERE b.id = %s
            """,
            (build_id,),
        )
        row = cur.fetchone()
        if not row:
            raise LookupError(f"build с id={build_id} не найдена")
        return dict(row)


def update_build_status(build_id: int, status: str) -> None:
    """Обновляет build.status по результату проверки целостности."""
    with db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE build SET status = %s WHERE id = %s",
            (status, build_id),
        )


# ---------------------------------------------------------------------------
# test_run / test_run_result / test_case
# ---------------------------------------------------------------------------

def load_run_results_by_build(build_id: int) -> List[Tuple[str, str]]:
    """
    Возвращает список (test_case_name, result_name) для сборки.

    test_run хранит фактические результаты (FK result_id -> test_run_result);
    test_case содержит человекочитаемое имя тест-кейса.
    """
    with db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT tc.name, res.name
            FROM test_run tr
            JOIN test_case tc ON tc.id = tr.test_case_id
            JOIN test_run_result res ON res.id = tr.result_id
            WHERE tr.build_id = %s
            ORDER BY tc.name
            """,
            (build_id,),
        )
        return [(r[0], r[1]) for r in cur.fetchall()]


# ---------------------------------------------------------------------------
# bug / priority
# ---------------------------------------------------------------------------

def load_defects_for_build(build_id: int) -> List[Dict[str, Any]]:
    """Дефекты, привязанные к test_run'ам данной сборки."""
    with db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT b.id, p.name
            FROM bug b
            JOIN priority p ON p.id = b.priority_id
            JOIN test_run tr ON tr.id = b.test_run_id
            WHERE tr.build_id = %s
            ORDER BY b.id
            """,
            (build_id,),
        )
        return [{"bug_id": str(r[0]), "priority": r[1]} for r in cur.fetchall()]


# ---------------------------------------------------------------------------
# Поиск тест-кейса по имени
# ---------------------------------------------------------------------------

def find_test_case_id(project_name: str, test_case_name: str) -> int:
    with db_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT tc.id
            FROM test_case tc
            JOIN game_project gp ON gp.id = tc.game_project_id
            WHERE gp.name = %s AND tc.name = %s
            """,
            (project_name, test_case_name),
        )
        row = cur.fetchone()
        if not row:
            raise LookupError(
                f"test_case '{test_case_name}' в проекте '{project_name}' не найден"
            )
        return row[0]
