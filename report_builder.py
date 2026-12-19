"""
Модуль формирования отчёта о тестировании.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


# Канонические имена результатов: приводим к нижнему регистру
KNOWN_RESULTS = ("passed", "failed", "blocked", "skipped")


# ---------------------------------------------------------------------------
# Счётчики результатов прогонов
# ---------------------------------------------------------------------------

def count_results(runs: List[Dict[str, Any]]) -> Dict[str, int]:
    """
    Создаёт счётчики passed/failed/blocked/skipped и проходит по прогонам.

    Параметры:
        runs - список словарей вида {"test_case_id": ..., "result": ...}.

    Возвращает:
        {"passed": int, "failed": int, "blocked": int, "skipped": int,
         "other": int}
    """
    # Счётчики
    counters: Dict[str, int] = {name: 0 for name in KNOWN_RESULTS}
    counters["other"] = 0

    # Проход по прогонам
    for run in runs:
        raw = str(run.get("result", "")).strip().lower()
        if raw in counters:
            counters[raw] += 1
        else:
            counters["other"] += 1

    return counters


# ---------------------------------------------------------------------------
# Счётчики дефектов по приоритетам
# ---------------------------------------------------------------------------

def count_defects_by_priority(defects: List[Dict[str, Any]]) -> Dict[str, int]:
    """
    Создаёт счётчики дефектов по приоритетам и проходит по дефектам.

    Параметры:
        defects - список словарей вида {"bug_id": ..., "priority": ...}.

    Возвращает:
        {"Critical": int, "High": int, "Medium": int, "Low": int,
         "Unknown": int}
    """
    # Счётчики приоритетов
    counters: Dict[str, int] = {
        "Critical": 0,
        "High": 0,
        "Medium": 0,
        "Low": 0,
        "Unknown": 0,
    }

    # Проход по дефектам
    for defect in defects:
        raw = str(defect.get("priority", "")).strip()
        # Приводим к каноническому виду
        key = raw.capitalize() if raw else "Unknown"
        if key not in counters:
            key = "Unknown"
        counters[key] += 1

    return counters


# ---------------------------------------------------------------------------
# Процент прохождения
# ---------------------------------------------------------------------------

def calculate_pass_rate(result_counters: Dict[str, int]) -> float:
    """
    Вычисляет процент прохождения: passed / (passed + failed + blocked).
    """
    numerator = result_counters.get("passed", 0)
    denominator = (
        result_counters.get("passed", 0)
        + result_counters.get("failed", 0)
        + result_counters.get("blocked", 0)
    )
    if denominator == 0:
        return 0.0
    return round(numerator / denominator * 100, 2)


# ---------------------------------------------------------------------------
# Сборка, сериализация, возврат
# ---------------------------------------------------------------------------

def generate_test_report(
    runs: List[Dict[str, Any]],
    defects: List[Dict[str, Any]],
    metadata: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """
    Формирует отчёт о тестировании и возвращает его как словарь.

    Параметры:
        runs - список прогонов: {"test_case_id": ..., "result": ...}.
        defects - список дефектов: {"bug_id": ..., "priority": ...}.
        metadata - произвольные метаданные (project, build, период).

    Возвращает:
        Словарь отчёта.
    """

    result_counters = count_results(runs)

    priority_counters = count_defects_by_priority(defects)

    pass_rate = calculate_pass_rate(result_counters)

    total_runs = len(runs)
    total_defects = sum(priority_counters.values())

    # Детализация: упавшие тест-кейсы
    failed_test_cases = [
        r.get("test_case_id", "unknown")
        for r in runs
        if str(r.get("result", "")).strip().lower() == "failed"
    ]

    # Детализация: открытые дефекты высокого приоритета
    high_priority_defects = [
        d.get("bug_id", "unknown")
        for d in defects
        if str(d.get("priority", "")).strip().capitalize() in ("Critical", "High")
    ]

    report: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "metadata": metadata or {},
        "summary": {
            "total_test_runs": total_runs,
            "by_result": result_counters,
            "pass_rate_percent": pass_rate,
        },
        "defects": {
            "total": total_defects,
            "by_priority": priority_counters,
        },
        "details": {
            "failed_test_cases": failed_test_cases,
            "high_priority_defects": high_priority_defects,
        },
    }

    return report


# ---------------------------------------------------------------------------
# Загрузка JSON
# ---------------------------------------------------------------------------

def _load_json_list(path: str) -> List[Dict[str, Any]]:
    """Читает JSON-массив объектов; проверяет базовую структуру."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"{path}: ожидался JSON-массив")
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"{path}: элемент #{i} не является объектом")
    return raw


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _main(argv: List[str]) -> int:
    cli = argparse.ArgumentParser(
        description="Формирование отчёта о тестировании (runs + defects -> JSON)."
    )
    cli.add_argument("runs", nargs="?", default=None, help="JSON-файл прогонов")
    cli.add_argument("defects", nargs="?", default=None, help="JSON-файл дефектов")
    cli.add_argument("--from-db", action="store_true",
                     help="Загрузить runs и defects из PostgreSQL по build_id")
    cli.add_argument("--build-id", type=int, default=None)
    cli.add_argument("--output", type=str, default="reports/report.json")
    cli.add_argument("--project", type=str, default=None)
    cli.add_argument("--build", type=str, default=None)
    args = cli.parse_args(argv)

    if args.from_db:
        if args.build_id is None:
            print("Ошибка: --from-db требует --build-id", file=sys.stderr)
            return 1
        from db import load_run_results_by_build, load_defects_for_build, get_build_with_project
        try:
            build = get_build_with_project(args.build_id)
            runs = [{"test_case_id": n, "result": r}
                    for n, r in load_run_results_by_build(args.build_id)]
            defects = load_defects_for_build(args.build_id)
        except Exception as e:
            print(f"Ошибка чтения из БД: {e}", file=sys.stderr)
            return 1
        metadata = {
            "project": build["project_name"],
            "build": f"{build['version']} (#{build['build_number']})",
        }
    else:
        if not args.runs or not args.defects:
            print("Ошибка: укажите runs и defects или --from-db",
                  file=sys.stderr)
            return 1
        try:
            runs = _load_json_list(args.runs)
            defects = _load_json_list(args.defects)
        except FileNotFoundError as e:
            print(f"Ошибка: файл не найден: {e.filename}", file=sys.stderr)
            return 1
        except (json.JSONDecodeError, ValueError) as e:
            print(f"Ошибка чтения JSON: {e}", file=sys.stderr)
            return 1
        metadata = {}
        if args.project: metadata["project"] = args.project
        if args.build:   metadata["build"] = args.build

    report = generate_test_report(runs, defects, metadata)

    # Сериализация и сохранение
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Краткая сводка в консоль
    summary = report["summary"]
    print(f"Отчёт сохранён: {args.output}")
    print(f"  Прогонов:          {summary['total_test_runs']}")
    print(f"  Pass rate:         {summary['pass_rate_percent']}%")
    print(f"  Дефектов:          {report['defects']['total']}")
    for pr, cnt in report["defects"]["by_priority"].items():
        if cnt:
            print(f"    {pr}: {cnt}")

    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
