-- 005: ключ неповторяемого письма. ПЛ5 А3: одно уведомление контент-менеджеру на навык без материалов.

ALTER TABLE email_outbox ADD COLUMN dedup_key TEXT;

CREATE UNIQUE INDEX email_outbox_dedup_idx ON email_outbox (account_id, dedup_key) WHERE dedup_key IS NOT NULL;
