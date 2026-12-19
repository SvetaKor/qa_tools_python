"""
Модуль генерации тестовых данных для игрового профиля.
"""

from __future__ import annotations

import argparse
import json
import random
import string
import sys
from pathlib import Path
from typing import Any, Dict, List


# --- Вспомогательные функции для генерации отдельных значений ---

def _random_string(length: int = 10) -> str:
    """Генерирует случайную строку из букв и цифр."""
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choices(alphabet, k=length))


def _random_int(min_val: int = 0, max_val: int = 100) -> int:
    """Генерирует случайное целое число в заданном диапазоне."""
    return random.randint(min_val, max_val)


# ---------------------------------------------------------------------------
# Основная функция
# ---------------------------------------------------------------------------

def generate_test_data(
    schema: Dict[str, Dict[str, Any]],
    count: int,
    output_path: str,
    seed: int | None = None,
) -> List[Dict[str, Any]]:
    """
    Генерирует набор тестовых данных на основе схемы и сохраняет в JSON.

    Параметры:
        schema: словарь, описывающий поля. Пример:
            {
                "player_id": {"type": "uuid"},
                "username": {"type": "string", "min_len": 5, "max_len": 15},
                "level": {"type": "integer", "min": 1, "max": 100},
                "is_active": {"type": "boolean"}
            }
        count: количество генерируемых записей.
        output_path: путь для сохранения JSON-файла.
        seed: зерно для воспроизводимости (если None — результат случайный).

    Возвращает:
        Список сгенерированных записей.
    """
    # Установка зерна для воспроизводимости
    if seed is not None:
        random.seed(seed)

    records: List[Dict[str, Any]] = []

    # Цикл генерации записей
    for _ in range(count):
        record: Dict[str, Any] = {}
        # Генерация каждого поля по его описанию
        for field_name, field_spec in schema.items():
            field_type = field_spec.get("type", "string")

            if field_type == "string":
                min_len = field_spec.get("min_len", 5)
                max_len = field_spec.get("max_len", 20)
                record[field_name] = _random_string(random.randint(min_len, max_len))
            elif field_type == "integer":
                min_val = field_spec.get("min", 0)
                max_val = field_spec.get("max", 100)
                record[field_name] = _random_int(min_val, max_val)
            elif field_type == "boolean":
                record[field_name] = random.choice([True, False])
            elif field_type == "uuid":
                # Простая имитация UUID на основе случайных чисел
                record[field_name] = f"{_random_string(8)}-{_random_string(4)}-{_random_string(4)}-{_random_string(4)}-{_random_string(12)}"
            else:
                # Неизвестный тип — подставляем строку-заглушку
                record[field_name] = _random_string()

        # Добавление записи в список
        records.append(record)

    # Сериализация в JSON
    json_data = json.dumps(records, indent=2, ensure_ascii=False)

    # Сохранение в файл
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json_data, encoding="utf-8")

    return records


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _main(argv: List[str]) -> int:
    cli = argparse.ArgumentParser(description="Генерация тестовых данных по схеме.")
    cli.add_argument("--count",  type=int, default=10, help="Количество записей")
    cli.add_argument("--output", type=str, default="generated_data/test_data.json")
    cli.add_argument("--seed",   type=int, default=42)
    cli.add_argument("--schema", type=str, default=None)
    cli.add_argument("--save-to-db", action="store_true",
                     help="Сохранить результат в test_data (PostgreSQL)")
    cli.add_argument("--test-case-id", type=int, default=None,
                     help="ID тест-кейса для test_data.test_case_id (обязателен с --save-to-db)")
    args = cli.parse_args(argv)

    # Схема по умолчанию — профиль игрока
    default_schema = {
        "player_id": {"type": "uuid"},
        "username":  {"type": "string", "min_len": 5, "max_len": 15},
        "level":     {"type": "integer", "min": 1, "max": 100},
        "is_active": {"type": "boolean"},
        "score":     {"type": "integer", "min": 0, "max": 99999},
    }

    # Загрузка схемы из файла, если указан --schema
    if args.schema:
        schema_path = Path(args.schema)
        if not schema_path.exists():
            print(f"Ошибка: файл схемы не найден: {args.schema}", file=sys.stderr)
            return 1
        try:
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            print(f"Ошибка: некорректный JSON в схеме: {e}", file=sys.stderr)
            return 1
        except OSError as e:
            print(f"Ошибка чтения файла схемы: {e}", file=sys.stderr)
            return 1
    else:
        schema = default_schema

    try:
        records = generate_test_data(
            schema=schema, count=args.count,
            output_path=args.output, seed=args.seed,
        )
    except Exception as e:
        print(f"Ошибка генерации: {e}", file=sys.stderr)
        return 1

    print(f"Сгенерировано {len(records)} записей и сохранено в {args.output}")

    if args.save_to_db:
        if args.test_case_id is None:
            print("Ошибка: --save-to-db требует --test-case-id", file=sys.stderr)
            return 1
        from db import save_test_data
        try:
            data_id = save_test_data(records, args.test_case_id,
                                     generator_name="data_generator.py")
        except Exception as e:
            print(f"Ошибка записи в БД: {e}", file=sys.stderr)
            return 1
        print(f"Сохранено в test_data: id={data_id}, test_case_id={args.test_case_id}")

    return 0

if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
