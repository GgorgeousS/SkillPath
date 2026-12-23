ALTER TABLE feedback ADD COLUMN answer_read_at TIMESTAMPTZ;

CREATE INDEX feedback_unread_reply_idx ON feedback (account_id, id DESC)
    WHERE answered_at IS NOT NULL AND answer_read_at IS NULL;
