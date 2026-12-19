"""
Модуль проверки целостности артефакта сборки.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Tuple


# Размер блока чтения: 64 КБ — компромисс между скоростью и памятью.
BLOCK_SIZE = 64 * 1024


# ---------------------------------------------------------------------------
# Вычисление SHA-256 файла
# ---------------------------------------------------------------------------

def compute_sha256(file_path: str, block_size: int = BLOCK_SIZE) -> str:
    """
    Потоково вычисляет SHA-256 файла.

    Возвращает hex-строку в нижнем регистре.
    Выбрасывает FileNotFoundError / OSError при проблемах с файлом.
    """
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(block_size)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()

# ---------------------------------------------------------------------------
# Сравнение ожидаемых параметров файла с реальными
# ---------------------------------------------------------------------------

def check_build_integrity(
    file_path: str,
    expected_size: int,
    expected_sha256: str,
) -> Tuple[bool, str]:
    """
    Проверяет целостность артефакта сборки.

    Параметры:
        file_path: путь к файлу сборки.
        expected_size: ожидаемый размер в байтах (build.size_bytes).
        expected_sha256: ожидаемая контрольная сумма (build.checksum).

    Возвращает:
        (ok, reason)
        ok - True, если все проверки пройдены.
        reason — человекочитаемая причина.
    """
    # --- Проверка: файл существует? ---
    path = Path(file_path)
    if not path.exists():
        return False, f"файл не найден: {file_path}"
    if not path.is_file():
        return False, f"путь не является файлом: {file_path}"

    # --- Проверка: размер совпадает? ---
    actual_size = path.stat().st_size
    if actual_size != expected_size:
        return False, (
            f"неверный размер: ожидалось {expected_size} байт, "
            f"получено {actual_size} байт"
        )

    # --- Вычислить SHA-256 потоково ---
    try:
        actual_sha256 = compute_sha256(str(path))
    except OSError as e:
        return False, f"ошибка чтения файла: {e}"

    # --- Проверка: хеш совпадает? ---
    # Приводим к нижнему регистру
    expected_normalized = expected_sha256.strip().lower()
    if actual_sha256 != expected_normalized:
        return False, (
            f"неверная контрольная сумма: ожидалось {expected_normalized}, "
            f"получено {actual_sha256}"
        )
    
    return True, "проверка целостности пройдена"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _main(argv: list[str]) -> int:
    cli = argparse.ArgumentParser(
        description="Проверка целостности артефакта сборки (размер + SHA-256)."
    )
    cli.add_argument("path", help="Путь к файлу сборки")
    cli.add_argument("--size", type=int, default=None,
                     help="Ожидаемый размер в байтах (build.size_bytes)")
    cli.add_argument("--sha256", type=str, default=None,
                     help="Ожидаемая контрольная сумма (build.checksum)")
    cli.add_argument("--build-id", type=int, default=None,
                     help="ID сборки в БД: ожидаемые size и checksum берутся из build")
    cli.add_argument("--update-status", action="store_true",
                     help="Обновить build.status (VERIFIED / CORRUPTED) по результату")
    args = cli.parse_args(argv)

    if args.build_id is not None:
        from db import get_build
        try:
            build = get_build(args.build_id)
        except LookupError as e:
            print(f"Ошибка: {e}", file=sys.stderr)
            return 1
        expected_size = build["size_bytes"]
        expected_sha = build["checksum"]
    else:
        if args.size is None or args.sha256 is None:
            print("Ошибка: укажите --size и --sha256 или --build-id",
                  file=sys.stderr)
            return 1
        expected_size = args.size
        expected_sha = args.sha256

    try:
        ok, reason = check_build_integrity(args.path, expected_size, expected_sha)
    except Exception as e:
        print(f"Ошибка проверки: {e}", file=sys.stderr)
        return 1

    status = "OK" if ok else "FAIL"
    print(f"[{status}] {reason}")

    if args.build_id is not None and args.update_status:
        from db import update_build_status
        new_status = "VERIFIED" if ok else "CORRUPTED"
        try:
            update_build_status(args.build_id, new_status)
            print(f"Статус build id={args.build_id} обновлён: {new_status}")
        except Exception as e:
            print(f"Не удалось обновить статус: {e}", file=sys.stderr)
            return 1

    return 0 if ok else 2

if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
