Инструментальное решение для поддержки процессов тестирования игр в отделе контроля качества. Процедурная реализация на Python.

В состав решения входят пять инструментов:

| Инструмент | Назначение |
|---|---|
| `log_parser.py` | Парсинг и анализ логов Unity / Unreal Engine, группировка ошибок по типам |
| `data_generator.py` | Генерация тестовых данных по JSON-схеме с воспроизводимым seed |
| `build_integrity.py` | Проверка целостности артефакта сборки: размер + SHA-256 |
| `run_comparator.py` | Сравнение двух прогонов тестов, выявление регрессий |
| `report_builder.py` | Формирование отчёта о тестировании: метрики и дефекты |

Инструменты работают с файлами и опционально с реляционной базой данных PostgreSQL.

## Требования

- Python 3.11+
- PostgreSQL 15+ (для режимов с БД)
- `psycopg2-binary`, `pytest`, `pytest-cov` (см. `requirements*.txt`)
- Специальное оборудование не требуется

## Установка

```bash
python -m venv .venv
source .venv/bin/activate # Linux/macOS
.venv\Scripts\activate # Windows (PowerShell)
pip install -r requirements.txt
pip install -r requirements-dev.txt # для тестов
```

## Развёртывание базы данных

Выполняется один раз. Скрипты лежат в пакете `db/`:

```bash
createdb qa_tools
psql -d qa_tools -f db/schema.sql
psql -d qa_tools -f db/seed.sql
psql -d qa_tools -f db/seed_demo.sql
```

Проверка:

```bash
psql -d qa_tools -c "\dt" # 16 таблиц
psql -d qa_tools -c "SELECT * FROM test_run_result ORDER BY id;"
psql -d qa_tools -c "SELECT id, version, status FROM build ORDER BY id;"
```

`db/seed_demo.sql` создаёт демонстрационный набор: проект `Game X`, три тест-кейса `TC-001`–`TC-003`, две сборки (`1.0.0` VERIFIED и `1.0.1` CREATED), 
прогоны для обеих сборок с регрессией `TC-002` между сборками 1 и 2 и один баг с приоритетом `HIGH`.

## Настройка подключения к БД

Параметры берутся из переменных окружения. Поддерживаются два варианта: единая DSN-строка (в приоритете) или набор переменных.

```text
QA_DB_DSN=host=localhost port=5432 dbname=qa_tools user=qa_tester password=qa_tester
# либо:
QA_DB_HOST=localhost
QA_DB_PORT=5432
QA_DB_NAME=qa_tools
QA_DB_USER=qa_tester
QA_DB_PASSWORD=qa_tester
```

Пример для PowerShell:

```powershell
$env:QA_DB_HOST = "localhost"
$env:QA_DB_PORT = "5432"
$env:QA_DB_NAME = "qa_tools"
$env:QA_DB_USER = "qa_tester"
$env:QA_DB_PASSWORD = "qa_tester"
```

Если флаги работы с БД не заданы, инструменты не обращаются к СУБД и не требуют установленного `psycopg2`.

## Запуск инструментов

Запускать из корня репозитория (каталог, где лежит пакет `db/`).

### `logs` - парсинг логов

```bash
python log_parser.py examples/unity.log --top 10
python log_parser.py examples/unreal.log --top 5
```

Вывод: число ошибок, число уникальных типов, топ типов по частоте с примерами сообщений.

### `data` - генерация тестовых данных

```bash
python data_generator.py --count 10 --seed 42 --output generated_data/test_data.json
python data_generator.py --schema schema.json --count 5 --output out.json
python data_generator.py --count 10 --seed 42 --output generated_data/test_data.json \
  --save-to-db --test-case-id 1
```

Флаги:

| Флаг | Назначение |
|---|---|
| `--count N` | Количество записей (по умолчанию 10) |
| `--output FILE` | Путь к выходному JSON |
| `--seed N` | Seed для воспроизводимости (по умолчанию 42) |
| `--schema FILE` | JSON-схема; если не задана - «профиль игрока» |
| `--save-to-db` | Записать результат в `test_data` (JSONB) |
| `--test-case-id N` | ID тест-кейса; обязателен с `--save-to-db` |

### `build` - проверка целостности сборки

```bash
python build_integrity.py path/to/build.zip --size 1024 --sha256 <hex>
python build_integrity.py path/to/build.zip --build-id 2 --update-status
```

Флаги:

| Флаг | Назначение |
|---|---|
| `--size N` | Ожидаемый размер в байтах |
| `--sha256 HEX` | Ожидаемый SHA-256 (hex) |
| `--build-id N` | Взять `size_bytes` и `checksum` из `build` по ID |
| `--update-status` | Обновить `build.status`: `VERIFIED` / `CORRUPTED` |

При `--build-id` флаги `--size` и `--sha256` не нужны.

### `runs` - сравнение прогонов

```bash
python run_comparator.py examples/prev.json examples/curr.json --output diff.json
python run_comparator.py --from-db --prev-build 1 --curr-build 2 --output diff.json
```

Вывод: количество тест-кейсов в каждом прогоне, число расхождений, строки `TC-XXX: PASSED -> FAILED`. При дубликате `test_case_id` в `prev` в `stderr`
выводится предупреждение.

### `report` - формирование отчёта

```bash
python report_builder.py examples/prev.json examples/defects.json \
  --output reports/report.json --project "Game X" --build "1.0.1"
python report_builder.py --from-db --build-id 2 --output reports/report.json
```

Отчёт в JSON содержит `summary` (`total_test_runs`, `by_result`, `pass_rate_percent`), `defects` (`total`, `by_priority`) и 
`details` (`failed_test_cases`, `high_priority_defects`).

## Коды возврата CLI

| Код | Значение |
|---|---|
| 0 | Успех |
| 1 | Ошибка аргументов, ввода-вывода или БД |
| 2 | Проверка целостности сборки не пройдена (`[FAIL]`) |

## Сквозной сценарий

```bash
# 1. БД
psql -d qa_tools -f db/schema.sql
psql -d qa_tools -f db/seed.sql
psql -d qa_tools -f db/seed_demo.sql

# 2. Данные
python data_generator.py --count 10 --seed 42 \
  --output generated_data/test_data.json --save-to-db --test-case-id 1

# 3. Сборка
python build_integrity.py artifacts/build_1.0.1.zip --build-id 2 --update-status

# 4. Сравнение прогонов
python run_comparator.py --from-db --prev-build 1 --curr-build 2 --output diff.json

# 5. Отчёт
python report_builder.py --from-db --build-id 2 --output reports/report.json

# 6. Проверка в psql
psql -d qa_tools -c "SELECT id, test_case_id, generator_name, jsonb_array_length(payload) FROM test_data;"
psql -d qa_tools -c "SELECT id, status FROM build ORDER BY id;"
```

Ожидаемо: в `test_data` одна строка с `generator_name='data_generator.py'` и 10 записями; 
`build.status` для id=2 обновлён на `CORRUPTED` (если реальный файл не совпал с демо-хэшем) или `VERIFIED`; 
в `diff.json` - регрессия `TC-002`; 
в `report.json` - `pass_rate_percent` 66.67, один дефект `HIGH`, метаданные `project` и `build` из БД.

## Тесты

```bash
# Базовый прогон (без БД) - 77 тестов
pytest -m "not db"

# CLI-тесты через subprocess - 5 тестов
pytest tests/test_cli_subprocess.py -v

# Интеграционные тесты с PostgreSQL - 11 тестов
pytest -m db tests/test_db.py -v

# Покрытие
pytest -m "not db" --cov=. --cov-report=term-missing --cov-report=html
```

Для запуска `test_db.py` база должна быть развёрнута (`schema.sql` + `seed.sql`). 
Если PostgreSQL недоступна, db-тесты помечаются `skip`, а не падают. Маркер `db` объявлен в `pytest.ini`.

В состав тестов входят регрессионные проверки на исправленные дефекты:
`test_log_parser.py::test_detect_engine_unity` (Unity-лог с timestamp-префиксом)
и `test_data_generator.py::test_cli_save_to_db_calls_repository` (ветка `--save-to-db`).

## Тестовые данные

- `db/seed.sql` - справочники (`bug_status`, `priority`, `test_run_result`).
- `db/seed_demo.sql` - демонстрационный набор для сквозного сценария.
- `examples/*.log` - примеры логов Unity и Unreal.
- `examples/prev.json`, `curr.json`, `defects.json` - примеры для `runs` и `report`.
- Файл сборки для `build` - любой файл с известными `size` и `sha256`; для демонстрации `--build-id 2` можно использовать любой файл,
  ожидаемый хэш `bbb…` из `seed_demo.sql` заведомо не совпадёт и покажет `[FAIL]` + обновление статуса на `CORRUPTED`.

Подробное описание архитектуры, моделей данных, алгоритмов и результатов тестирования - в пояснительной записке (главы 1–5).
