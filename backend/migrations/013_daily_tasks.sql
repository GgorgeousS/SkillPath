CREATE TABLE daily_tasks (
    id BIGSERIAL PRIMARY KEY,
    step_id BIGINT NOT NULL REFERENCES plan_steps(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    minutes INTEGER NOT NULL CHECK (minutes > 0),
    scheduled_on DATE NOT NULL,
    done BOOLEAN NOT NULL DEFAULT false,
    done_at TIMESTAMPTZ
);
CREATE INDEX daily_tasks_step_idx ON daily_tasks(step_id);
ALTER TABLE daily_tasks ENABLE ROW LEVEL SECURITY;
