ALTER TABLE feedback
    DROP CONSTRAINT feedback_user_id_fkey,
    ADD CONSTRAINT feedback_account_id_fkey
        FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE;

ALTER TABLE email_outbox
    DROP CONSTRAINT email_outbox_account_id_fkey,
    ADD CONSTRAINT email_outbox_account_id_fkey
        FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE;

CREATE INDEX email_outbox_account_idx ON email_outbox (account_id)
    WHERE account_id IS NOT NULL;
