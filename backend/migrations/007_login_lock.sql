-- 007: блокировка входа после неудачных попыток (задача 6.2).
-- Счётчик и срок блокировки хранятся в базе; для адресов без учётной записи - в login_failures (по хешу адреса).
ALTER TABLE accounts
    ADD COLUMN failed_attempts SMALLINT NOT NULL DEFAULT 0,
    ADD COLUMN locked_until    TIMESTAMPTZ;

CREATE TABLE login_failures (
    email_hash      TEXT PRIMARY KEY,
    failed_attempts SMALLINT NOT NULL DEFAULT 0,
    locked_until    TIMESTAMPTZ,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX login_failures_updated_at_idx ON login_failures (updated_at);
ALTER TABLE login_failures ENABLE ROW LEVEL SECURITY;
