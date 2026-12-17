-- Подтверждение email, восстановление пароля и очистка устаревших полей профиля.
ALTER TABLE accounts ADD COLUMN email_verified_at TIMESTAMPTZ;
UPDATE accounts SET email_verified_at = now();
UPDATE accounts SET status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'active')
WHERE status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'unconfirmed');

CREATE TABLE account_tokens (
    token_hash TEXT PRIMARY KEY,
    account_id BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    purpose TEXT NOT NULL CHECK (purpose IN ('confirm_email', 'reset_password')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    UNIQUE (account_id, purpose)
);
ALTER TABLE account_tokens ENABLE ROW LEVEL SECURITY;
UPDATE accounts a SET name = btrim(u.state #>> '{profile,name}') FROM user_state u
WHERE u.account_id = a.id AND jsonb_typeof(u.state #> '{profile,name}') = 'string'
  AND length(btrim(u.state #>> '{profile,name}')) BETWEEN 1 AND 100;
UPDATE user_state SET state = state - 'profile' WHERE state ? 'profile';
