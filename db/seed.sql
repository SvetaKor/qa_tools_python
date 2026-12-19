INSERT INTO bug_status (name) VALUES
    ('OPEN'), ('IN_PROGRESS'), ('FIXED'), ('VERIFIED'), ('CLOSED'), ('REOPENED')
ON CONFLICT (name) DO NOTHING;

INSERT INTO priority (name) VALUES
    ('CRITICAL'), ('HIGH'), ('MEDIUM'), ('LOW'), ('UNKNOWN')
ON CONFLICT (name) DO NOTHING;

INSERT INTO test_run_result (name) VALUES
    ('PASSED'), ('FAILED'), ('BLOCKED'), ('SKIPPED'), ('OTHER')
ON CONFLICT (name) DO NOTHING;
