"""
Подключение к PostgreSQL для инструментов тестирования.

Параметры берутся из переменных окружения:
  QA_DB_DSN - полная DSN-строка (приоритет)
  или набор QA_DB_HOST / QA_DB_PORT / QA_DB_NAME / QA_DB_USER / QA_DB_PASSWORD.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

import psycopg2
from psycopg2.extensions import connection as PGConnection


def get_dsn() -> str:
    dsn = os.environ.get("QA_DB_DSN")
    if dsn:
        return dsn
    host = os.environ.get("QA_DB_HOST", "localhost")
    port = os.environ.get("QA_DB_PORT", "5432")
    name = os.environ.get("QA_DB_NAME", "qa_tools")
    user = os.environ.get("QA_DB_USER", "qa_tester")
    password = os.environ.get("QA_DB_PASSWORD", "qa_tester")
    return f"host={host} port={port} dbname={name} user={user} password={password}"


@contextmanager
def db_connection() -> Iterator[PGConnection]:
    """Контекстный менеджер подключения: commit при успехе, rollback при ошибке."""
    conn = psycopg2.connect(get_dsn())
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
