"""
Модуль парсинга и анализа лог-файлов Unity и Unreal Engine.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Регулярные выражения
# ---------------------------------------------------------------------------

# Unreal Engine: [2026.10.23-12.00.01:123][  0]LogTemp: Error: message
UE_LINE_PATTERN = re.compile(
    r"^\[(?P<timestamp>\d{4}\.\d{2}\.\d{2}-\d{2}\.\d{2}\.\d{2}:\d{3})\]"
    r"\[\s*\d+\]"
    r"(?P<category>Log[A-Za-z0-9_]+):\s*"
    r"(?P<verbosity>Fatal|Error|Warning|Display|Log|Verbose|VeryVerbose):\s*"
    r"(?P<message>.*)$"
)

# Unity: возможный префикс [2026-10-23 12:00:01.123]
UNITY_TS_PREFIX = re.compile(
    r"^\[(?P<timestamp>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?)\]\s*"
)

# Unity: исключение в начале строки — NullReferenceException: message
UNITY_EXCEPTION_PATTERN = re.compile(
    r"^(?P<error_type>[A-Za-z_][A-Za-z0-9_.]*(?:Exception|Error)):\s*"
    r"(?P<message>.*)$"
)

# Unity/общий случай: [ERROR] message, ERROR: message, [WARN] message, ...
UNITY_LEVEL_PATTERN = re.compile(
    r"^\[?(?P<level>ERROR|WARN(?:ING)?|INFO)\]?:?\s*(?P<message>.*)$",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Сопоставление уровней
# ---------------------------------------------------------------------------

UE_VERBOSITY_TO_LEVEL: Dict[str, str] = {
    "Fatal": "ERROR",
    "Error": "ERROR",
    "Warning": "WARN",
    "Display": "INFO",
    "Log": "INFO",
    "Verbose": "INFO",
    "VeryVerbose": "INFO",
}

UNITY_LEVEL_MAP: Dict[str, str] = {
    "ERROR": "ERROR",
    "WARN": "WARN",
    "WARNING": "WARN",
    "INFO": "INFO",
}


# ---------------------------------------------------------------------------
# Определение формата лога
# ---------------------------------------------------------------------------

def detect_engine(file_path: str) -> str:
    """
    Определяет движок по первым 100 строкам лога.

    Возвращает 'unreal', 'unity' или 'unknown'.
    """
    unreal_score = 0
    unity_score = 0

    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            if i >= 100:
                break

            if UE_LINE_PATTERN.match(line):
                unreal_score += 1

            stripped = UNITY_TS_PREFIX.sub("", line)
            if (
                UNITY_EXCEPTION_PATTERN.match(stripped)
                or UNITY_LEVEL_PATTERN.match(stripped)
                or "Initialize engine version" in line
                or "Mono path[" in line
            ):
                unity_score += 1

    if unreal_score > unity_score:
        return "unreal"
    if unity_score > 0:
        return "unity"
    return "unknown"


# ---------------------------------------------------------------------------
# Парсеры отдельных строк
# ---------------------------------------------------------------------------

def parse_unreal_line(line: str) -> Optional[Tuple[str, str, str]]:
    """
    Разбирает одну строку лога Unreal Engine.

    Возвращает (level, error_type, message) или None, если строка не соответствует формату.
    """
    m = UE_LINE_PATTERN.match(line)
    if not m:
        return None

    verbosity = m.group("verbosity")
    level = UE_VERBOSITY_TO_LEVEL.get(verbosity, "INFO")
    category = m.group("category")
    message = m.group("message").strip()

    # Тип ошибки для Unreal — категория лога
    return level, category, message


def parse_unity_line(line: str) -> Optional[Tuple[str, str, str]]:
    """
    Разбирает одну строку лога Unity.

    Поддерживает три варианта:
        1. [2026-10-23 12:00:01] NullReferenceException: message
        2. NullReferenceException: message
        3. [2026-10-23 12:00:01] ERROR: message
    Возвращает (level, error_type, message) или None.
    """
    # Отрезаем необязательный префикс с датой
    ts = UNITY_TS_PREFIX.match(line)
    if ts:
        line = line[ts.end():]

    # Вариант 1–2: исключение в начале строки
    exc = UNITY_EXCEPTION_PATTERN.match(line)
    if exc:
        return "ERROR", exc.group("error_type"), exc.group("message").strip()

    # Вариант 3: явный уровень [ERROR]/ERROR:
    lvl = UNITY_LEVEL_PATTERN.match(line)
    if lvl:
        raw_level = lvl.group("level").upper()
        level = UNITY_LEVEL_MAP.get(raw_level, "INFO")
        message = lvl.group("message").strip()
        # Тип ошибки — часть сообщения до двоеточия, иначе первые 80 символов
        error_type = message.split(":", 1)[0].strip() if ":" in message else message[:80]
        return level, error_type, message

    return None


def _fallback_parser(line: str) -> Optional[Tuple[str, str, str]]:
    """Используется, если формат не определён: сначала Unreal, затем Unity."""
    return parse_unreal_line(line) or parse_unity_line(line)


# ---------------------------------------------------------------------------
# Основная функция
# ---------------------------------------------------------------------------

def parse_log_file(file_path: str) -> Tuple[Dict[str, List[str]], int]:
    """
    Парсит лог-файл и группирует записи уровня ERROR по типу ошибки.

    Параметры:
        file_path — путь к лог-файлу (.txt, .log).

    Возвращает:
        (errors_by_type, total_errors)
        errors_by_type: {тип_ошибки: [список_сообщений]}
        total_errors: общее число записей уровня ERROR.

    Исключения:
        FileNotFoundError — если файл не существует.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Файл лога не найден: {file_path}")

    # Подготовительный шаг: выбор парсера по формату лога
    engine = detect_engine(file_path)
    parser: Callable[[str], Optional[Tuple[str, str, str]]]
    if engine == "unreal":
        parser = parse_unreal_line
    elif engine == "unity":
        parser = parse_unity_line
    else:
        parser = _fallback_parser

    # Создание пустого словаря ошибок
    errors_by_type: Dict[str, List[str]] = {}
    total_errors = 0

    # Открытие файла и проход по строкам
    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.rstrip("\n").rstrip("\r")
            if not line.strip():
                continue

            parsed = parser(line)
            if parsed is None:
                continue

            level, error_type, message = parsed

            # Если уровень ERROR — добавить в словарь по типу
            if level != "ERROR":
                continue

            key = error_type if error_type else "unknown"
            errors_by_type.setdefault(key, []).append(message)
            total_errors += 1

    return errors_by_type, total_errors


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _main(argv: List[str]) -> int:
    cli = argparse.ArgumentParser(
        description="Парсинг и анализ лог-файлов Unity/Unreal Engine."
    )
    cli.add_argument("path", help="Путь к лог-файлу (.txt, .log)")
    cli.add_argument(
        "--top",
        type=int,
        default=10,
        help="Сколько типов ошибок вывести (по умолчанию 10)",
    )
    args = cli.parse_args(argv)

    try:
        errors, total = parse_log_file(args.path)
    except FileNotFoundError as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return 1

    print(f"Файл: {args.path}")
    print(f"Всего ошибок: {total}")
    print(f"Уникальных типов: {len(errors)}")
    print()

    for error_type, messages in sorted(
        errors.items(), key=lambda kv: -len(kv[1])
    )[: args.top]:
        print(f"  {error_type}: {len(messages)}")
        for msg in messages[:3]:
            print(f"    - {msg[:100]}")
        if len(messages) > 3:
            print(f"    ... и ещё {len(messages) - 3}")

    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
