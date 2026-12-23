ALTER TABLE email_outbox
    ALTER COLUMN body DROP NOT NULL,
    ADD COLUMN delivery_status TEXT NOT NULL DEFAULT 'logged'
        CHECK (delivery_status IN ('logged', 'sending', 'accepted', 'failed')),
    ADD COLUMN provider_message_id TEXT;
