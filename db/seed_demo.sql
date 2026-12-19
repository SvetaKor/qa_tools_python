-- Демонстрационный набор для сквозного сценария:
-- 2 сборки, 3 тест-кейса, регрессия TC-002 между сборками 1 и 2, один баг.

INSERT INTO game_project (id, name) VALUES (1, 'Game X')
ON CONFLICT (id) DO NOTHING;

INSERT INTO tester (id, first_name, last_name) VALUES (1, 'Ivan', 'Petrov')
ON CONFLICT (id) DO NOTHING;

INSERT INTO platform (id, name) VALUES (1, 'PC')
ON CONFLICT (id) DO NOTHING;

INSERT INTO device (id, name) VALUES (1, 'PC-Desktop')
ON CONFLICT (id) DO NOTHING;

INSERT INTO test_case (id, game_project_id, name, test_type, description) VALUES
    (1, 1, 'TC-001', 'FUNCTIONAL', 'Smoke-проверка запуска'),
    (2, 1, 'TC-002', 'FUNCTIONAL', 'Проверка авторизации'),
    (3, 1, 'TC-003', 'FUNCTIONAL', 'Проверка сохранения')
ON CONFLICT (id) DO NOTHING;

INSERT INTO build (id, platform_id, project_id, version, build_number,
                   description, status, artifact_path, checksum, size_bytes, is_current)
VALUES (1, 1, 1, '1.0.0', 1, 'Первая сборка', 'VERIFIED',
        'artifacts/build_1.0.0.zip',
        'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
        1024, FALSE)
ON CONFLICT (id) DO NOTHING;

INSERT INTO build (id, platform_id, project_id, version, build_number,
                   description, status, artifact_path, checksum, size_bytes, is_current)
VALUES (2, 1, 1, '1.0.1', 2, 'Вторая сборка (с регрессией)', 'CREATED',
        'artifacts/build_1.0.1.zip',
        'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb',
        1024, TRUE)
ON CONFLICT (id) DO NOTHING;

-- test_run: build 1 - все PASSED; build 2 - TC-002 FAILED (регрессия)
INSERT INTO test_run (test_case_id, build_id, result_id, device_id, tester_id)
SELECT 1, 1, res.id, 1, 1 FROM test_run_result res WHERE res.name = 'PASSED'
  AND NOT EXISTS (SELECT 1 FROM test_run WHERE test_case_id = 1 AND build_id = 1);
INSERT INTO test_run (test_case_id, build_id, result_id, device_id, tester_id)
SELECT 2, 1, res.id, 1, 1 FROM test_run_result res WHERE res.name = 'PASSED'
  AND NOT EXISTS (SELECT 1 FROM test_run WHERE test_case_id = 2 AND build_id = 1);
INSERT INTO test_run (test_case_id, build_id, result_id, device_id, tester_id)
SELECT 3, 1, res.id, 1, 1 FROM test_run_result res WHERE res.name = 'PASSED'
  AND NOT EXISTS (SELECT 1 FROM test_run WHERE test_case_id = 3 AND build_id = 1);

INSERT INTO test_run (test_case_id, build_id, result_id, device_id, tester_id)
SELECT 1, 2, res.id, 1, 1 FROM test_run_result res WHERE res.name = 'PASSED'
  AND NOT EXISTS (SELECT 1 FROM test_run WHERE test_case_id = 1 AND build_id = 2);
INSERT INTO test_run (test_case_id, build_id, result_id, device_id, tester_id)
SELECT 2, 2, res.id, 1, 1 FROM test_run_result res WHERE res.name = 'FAILED'
  AND NOT EXISTS (SELECT 1 FROM test_run WHERE test_case_id = 2 AND build_id = 2);
INSERT INTO test_run (test_case_id, build_id, result_id, device_id, tester_id)
SELECT 3, 2, res.id, 1, 1 FROM test_run_result res WHERE res.name = 'PASSED'
  AND NOT EXISTS (SELECT 1 FROM test_run WHERE test_case_id = 3 AND build_id = 2);

-- Один баг, привязанный к упавшему test_run в сборке 2
INSERT INTO bug (id, name, description, steps_of_reproduction,
                 status_id, priority_id, test_run_id, tester_id)
SELECT 1,
       'Авторизация падает при пустом пароле',
       'При вводе пустого пароля приложение аварийно завершается',
       '1. Открыть экран входа. 2. Оставить пароль пустым. 3. Нажать Войти.',
       (SELECT id FROM bug_status WHERE name = 'OPEN'),
       (SELECT id FROM priority   WHERE name = 'HIGH'),
       (SELECT id FROM test_run
        WHERE test_case_id = 2 AND build_id = 2 LIMIT 1),
       1
ON CONFLICT (id) DO NOTHING;
