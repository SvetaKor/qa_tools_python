"""
Модуль сравнения результатов двух прогонов тестов.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Tuple


# Тип одной пары: (test_case_id, result)
TestResult = Tuple[str, str]
# Тип элемента diff: (test_case_id, prev_result, curr_result)
DiffItem = Tuple[str, str, str]


# ---------------------------------------------------------------------------
# Построение словаря предыдущего прогона
# ---------------------------------------------------------------------------

def build_prev_map(prev: List[TestResult]) -> dict[str, str]:
    """
    Строит словарь {test_case_id: result} из списка результатов prev.
    """
    prev_map: dict[str, str] = {}
    for test_case_id, result in prev:
        if test_case_id in prev_map:
            print(
                f"Внимание: дубликат test_case_id={test_case_id} в prev, "
                f"используется первое значение",
                file=sys.stderr,
            )
            continue
        prev_map[test_case_id] = result
    return prev_map


# ---------------------------------------------------------------------------
# Сравнение прогонов
# ---------------------------------------------------------------------------

def compare_runs(
    prev: List[TestResult],
    curr: List[TestResult],
) -> List[DiffItem]:
    """
    Сравнивает два прогона и возвращает список расхождений.

    Параметры:
        prev - результаты предыдущего прогона: [(test_case_id, result), ...].
        curr - результаты текущего прогона: [(test_case_id, result), ...].

    Возвращает:
        Список (test_case_id, prev_result, curr_result) для тест-кейсов,
        которые присутствуют в обоих прогонах и чьи результаты различаются.
    """

    prev_map = build_prev_map(prev)

    diff: List[DiffItem] = []

    for test_case_id, curr_result in curr:
        if test_case_id not in prev_map:
            # тест-кейс отсутствовал в prev - это не регрессия, а новый тест
            continue

        prev_result = prev_map[test_case_id]
        if prev_result == curr_result:
            # результат не изменился - не регрессия
            continue

        diff.append((test_case_id, prev_result, curr_result))

    return diff


# ---------------------------------------------------------------------------
# Загрузка и сохранение JSON
# ---------------------------------------------------------------------------

def load_results_from_json(path: str) -> List[TestResult]:
    """
    Читает JSON-файл со списком результатов прогона.

    Ожидаемый формат:
        [
          {"test_case_id": "TC-001", "result": "PASSED"},
          {"test_case_id": "TC-002", "result": "FAILED"}
        ]

    Возвращает список кортежей (test_case_id, result).
    """
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"Ожидался JSON-массив, получено: {type(raw).__name__}")

    results: List[TestResult] = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"Элемент #{i} не является объектом")
        if "test_case_id" not in item or "result" not in item:
            raise ValueError(
                f"Элемент #{i}: нужны поля 'test_case_id' и 'result'"
            )
        results.append((str(item["test_case_id"]), str(item["result"])))
    return results


def save_diff_to_json(diff: List[DiffItem], path: str) -> None:
    """Сохраняет diff в JSON для последующей обработки или отчёта."""
    data = [
        {"test_case_id": tc, "prev_result": prev, "curr_result": curr}
        for tc, prev, curr in diff
    ]
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _main(argv: List[str]) -> int:
    cli = argparse.ArgumentParser(
        description="Сравнение результатов двух прогонов тестов."
    )
    cli.add_argument("prev", nargs="?", default=None,
                     help="JSON-файл предыдущего прогона")
    cli.add_argument("curr", nargs="?", default=None,
                     help="JSON-файл текущего прогона")
    cli.add_argument("--from-db", action="store_true",
                     help="Загрузить прогоны из test_run по build_id")
    cli.add_argument("--prev-build", type=int, default=None)
    cli.add_argument("--curr-build", type=int, default=None)
    cli.add_argument("--output", type=str, default=None)
    args = cli.parse_args(argv)

    if args.from_db:
        if args.prev_build is None or args.curr_build is None:
            print("Ошибка: --from-db требует --prev-build и --curr-build",
                  file=sys.stderr)
            return 1
        from db import load_run_results_by_build
        try:
            prev = load_run_results_by_build(args.prev_build)
            curr = load_run_results_by_build(args.curr_build)
        except Exception as e:
            print(f"Ошибка чтения из БД: {e}", file=sys.stderr)
            return 1
    else:
        if not args.prev or not args.curr:
            print("Ошибка: укажите prev и curr или --from-db",
                  file=sys.stderr)
            return 1
        try:
            prev = load_results_from_json(args.prev)
            curr = load_results_from_json(args.curr)
        except FileNotFoundError as e:
            print(f"Ошибка: файл не найден: {e.filename}", file=sys.stderr)
            return 1
        except (json.JSONDecodeError, ValueError) as e:
            print(f"Ошибка чтения JSON: {e}", file=sys.stderr)
            return 1

    diff = compare_runs(prev, curr)

    # Сводка
    print(f"Предыдущий прогон: {len(prev)} тест-кейсов")
    print(f"Текущий прогон:    {len(curr)} тест-кейсов")
    print(f"Расхождений:       {len(diff)}")
    print()

    for tc_id, prev_res, curr_res in diff:
        print(f"  {tc_id}: {prev_res} -> {curr_res}")

    if args.output:
        save_diff_to_json(diff, args.output)
        print(f"\nDiff сохранён: {args.output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
