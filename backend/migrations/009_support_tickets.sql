ALTER TABLE statuses DROP CONSTRAINT statuses_entity_type_check;
ALTER TABLE statuses ADD CONSTRAINT statuses_entity_type_check
    CHECK (entity_type IN ('account', 'direction', 'material', 'assessment', 'plan', 'ticket'));

INSERT INTO statuses (entity_type, code, title) VALUES
    ('ticket', 'new', 'Новое'),
    ('ticket', 'in_progress', 'В работе'),
    ('ticket', 'closed', 'Закрыто');

ALTER TABLE feedback
    ADD COLUMN subject TEXT NOT NULL DEFAULT 'Обращение в поддержку',
    ADD COLUMN status_id SMALLINT REFERENCES statuses(id),
    ADD COLUMN answer TEXT,
    ADD COLUMN answered_by BIGINT REFERENCES accounts(id) ON DELETE SET NULL,
    ADD COLUMN answered_at TIMESTAMPTZ;

UPDATE feedback SET status_id = (SELECT id FROM statuses WHERE entity_type = 'ticket' AND code = 'new');
ALTER TABLE feedback ALTER COLUMN status_id SET NOT NULL;

DO $$
DECLARE
    new_status SMALLINT;
BEGIN
    SELECT id INTO STRICT new_status FROM statuses WHERE entity_type = 'ticket' AND code = 'new';
    EXECUTE format('ALTER TABLE feedback ALTER COLUMN status_id SET DEFAULT %s', new_status);
END $$;

CREATE INDEX feedback_account_ticket_idx ON feedback (account_id, id DESC);
CREATE INDEX feedback_status_ticket_idx ON feedback (status_id, id DESC);
