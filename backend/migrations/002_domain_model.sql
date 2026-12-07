-- 002: схема по модели предметной области (docs/04-domain-model.md). user_state остаётся до перехода фронтенда на новые API (задача 4.5).

-- Справочник статусов (S3: новый статус - запись, без изменения кода).
CREATE TABLE statuses (
    id           SMALLSERIAL PRIMARY KEY,
    entity_type  TEXT NOT NULL CHECK (entity_type IN ('account', 'direction', 'material', 'assessment', 'plan')),
    code         TEXT NOT NULL,
    title        TEXT NOT NULL,
    UNIQUE (entity_type, code)
);
INSERT INTO statuses (entity_type, code, title) VALUES
    ('account',    'unconfirmed', 'Не подтверждена'),
    ('account',    'active',      'Активна'),
    ('account',    'blocked',     'Заблокирована'),
    ('account',    'deleted',     'Удалена'),
    ('direction',  'draft',       'Черновик'),
    ('direction',  'published',   'Опубликовано'),
    ('direction',  'archived',    'В архиве'),
    ('material',   'draft',       'Черновик'),
    ('material',   'published',   'Опубликовано'),
    ('material',   'archived',    'В архиве'),
    ('assessment', 'in_progress', 'В процессе'),
    ('assessment', 'completed',   'Завершена'),
    ('plan',       'active',      'Активен'),
    ('plan',       'archived',    'В архиве'),
    ('plan',       'completed',   'Выполнен');

-- Справочник направлений и навыков.
CREATE TABLE directions (
    id               BIGSERIAL PRIMARY KEY,
    code             TEXT NOT NULL UNIQUE,
    title            TEXT NOT NULL,
    description      TEXT NOT NULL DEFAULT '',
    typical_tasks    TEXT NOT NULL DEFAULT '',
    entry_threshold  SMALLINT NOT NULL CHECK (entry_threshold BETWEEN 1 AND 3),
    demand           SMALLINT NOT NULL CHECK (demand BETWEEN 1 AND 3),
    version          INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    status_id        SMALLINT NOT NULL REFERENCES statuses(id)
);

CREATE TABLE interest_areas (
    id           BIGSERIAL PRIMARY KEY,
    title        TEXT NOT NULL UNIQUE,
    description  TEXT NOT NULL DEFAULT ''
);

CREATE TABLE direction_interest_area (
    direction_id      BIGINT NOT NULL REFERENCES directions(id) ON DELETE CASCADE,
    interest_area_id  BIGINT NOT NULL REFERENCES interest_areas(id) ON DELETE CASCADE,
    PRIMARY KEY (direction_id, interest_area_id)
);
CREATE INDEX direction_interest_area_area_idx ON direction_interest_area (interest_area_id);

CREATE TABLE skills (
    id               BIGSERIAL PRIMARY KEY,
    code             TEXT NOT NULL UNIQUE,
    title            TEXT NOT NULL,
    section          TEXT NOT NULL,
    weight           NUMERIC(5, 2) NOT NULL CHECK (weight > 0),
    hours_per_level  INTEGER NOT NULL CHECK (hours_per_level > 0)
);

CREATE TABLE direction_skill (
    direction_id  BIGINT NOT NULL REFERENCES directions(id) ON DELETE CASCADE,
    skill_id      BIGINT NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    PRIMARY KEY (direction_id, skill_id)
);
CREATE INDEX direction_skill_skill_idx ON direction_skill (skill_id);

-- Навык skill_id зависит от prerequisite_id.
CREATE TABLE skill_prerequisite (
    skill_id         BIGINT NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    prerequisite_id  BIGINT NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    PRIMARY KEY (skill_id, prerequisite_id),
    CHECK (skill_id <> prerequisite_id)
);

-- Позиция (джун, мидл) внутри направления.
CREATE TABLE positions (
    id            BIGSERIAL PRIMARY KEY,
    direction_id  BIGINT NOT NULL REFERENCES directions(id) ON DELETE CASCADE,
    code          TEXT NOT NULL,
    title         TEXT NOT NULL,
    UNIQUE (direction_id, code)
);

CREATE TABLE skill_requirements (
    id              BIGSERIAL PRIMARY KEY,
    position_id     BIGINT NOT NULL REFERENCES positions(id) ON DELETE CASCADE,
    skill_id        BIGINT NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    required_level  SMALLINT NOT NULL CHECK (required_level BETWEEN 0 AND 3),
    mandatory       BOOLEAN NOT NULL DEFAULT false,
    UNIQUE (position_id, skill_id)
);

CREATE TABLE materials (
    id          BIGSERIAL PRIMARY KEY,
    title       TEXT NOT NULL,
    type        TEXT NOT NULL CHECK (type IN ('article', 'course', 'video', 'documentation')),
    url         TEXT NOT NULL,
    difficulty  SMALLINT NOT NULL CHECK (difficulty BETWEEN 1 AND 3),
    status_id   SMALLINT NOT NULL REFERENCES statuses(id)
);

CREATE TABLE skill_material (
    skill_id     BIGINT NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    material_id  BIGINT NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
    PRIMARY KEY (skill_id, material_id)
);
CREATE INDEX skill_material_material_idx ON skill_material (material_id);

-- Учётные записи: users -> accounts, id и хеши паролей сохраняются, сессии остаются действительными.
ALTER TABLE users RENAME TO accounts;
ALTER INDEX users_email_lower_idx RENAME TO accounts_email_lower_idx;
ALTER TABLE sessions RENAME COLUMN user_id TO account_id;
ALTER INDEX sessions_user_idx RENAME TO sessions_account_idx;
ALTER TABLE feedback RENAME COLUMN user_id TO account_id;
ALTER TABLE user_state RENAME COLUMN user_id TO account_id;

ALTER TABLE accounts
    ADD COLUMN role                TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'content_manager', 'admin')),
    ADD COLUMN status_id           SMALLINT REFERENCES statuses(id),
    ADD COLUMN study_pace          SMALLINT CHECK (study_pace BETWEEN 2 AND 40),
    ADD COLUMN reminders_on        BOOLEAN NOT NULL DEFAULT true,
    ADD COLUMN target_direction_id BIGINT REFERENCES directions(id) ON DELETE SET NULL,
    ADD COLUMN target_position_id  BIGINT REFERENCES positions(id) ON DELETE SET NULL,
    ADD COLUMN pd_consent_at       TIMESTAMPTZ;
-- Существующие аккаунты считаются подтверждёнными (решение по задаче 6.3).
UPDATE accounts SET status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'active');
ALTER TABLE accounts ALTER COLUMN status_id SET NOT NULL;

CREATE TABLE user_interest_area (
    account_id        BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    interest_area_id  BIGINT NOT NULL REFERENCES interest_areas(id) ON DELETE CASCADE,
    PRIMARY KEY (account_id, interest_area_id)
);

-- Оценка навыков и ответы (композиция: ответы удаляются вместе с оценкой).
CREATE TABLE skill_assessments (
    id                 BIGSERIAL PRIMARY KEY,
    account_id         BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    direction_id       BIGINT NOT NULL REFERENCES directions(id),
    position_id        BIGINT REFERENCES positions(id),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at       TIMESTAMPTZ,
    directory_version  INTEGER NOT NULL,
    readiness          SMALLINT CHECK (readiness BETWEEN 0 AND 100),
    status_id          SMALLINT NOT NULL REFERENCES statuses(id)
);
CREATE INDEX skill_assessments_account_idx ON skill_assessments (account_id, created_at DESC);

CREATE TABLE assessment_answers (
    id             BIGSERIAL PRIMARY KEY,
    assessment_id  BIGINT NOT NULL REFERENCES skill_assessments(id) ON DELETE CASCADE,
    skill_id       BIGINT NOT NULL REFERENCES skills(id),
    level          SMALLINT NOT NULL CHECK (level BETWEEN 0 AND 3),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (assessment_id, skill_id)
);

-- Карьерный план и шаги (композиция). Один активный план на пользователя проверяет сервис (задача 4.2).
CREATE TABLE career_plans (
    id             BIGSERIAL PRIMARY KEY,
    account_id     BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    assessment_id  BIGINT NOT NULL REFERENCES skill_assessments(id),
    position_id    BIGINT NOT NULL REFERENCES positions(id),
    pace           SMALLINT NOT NULL CHECK (pace BETWEEN 2 AND 40),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    target_date    DATE,
    completed_at   TIMESTAMPTZ,
    status_id      SMALLINT NOT NULL REFERENCES statuses(id)
);
CREATE INDEX career_plans_account_idx ON career_plans (account_id);

CREATE TABLE plan_steps (
    id               BIGSERIAL PRIMARY KEY,
    plan_id          BIGINT NOT NULL REFERENCES career_plans(id) ON DELETE CASCADE,
    skill_id         BIGINT NOT NULL REFERENCES skills(id),
    step_order       INTEGER NOT NULL CHECK (step_order >= 1),
    expected_result  TEXT NOT NULL DEFAULT '',
    labor_hours      INTEGER NOT NULL CHECK (labor_hours > 0),
    due_date         DATE,
    target_level     SMALLINT NOT NULL CHECK (target_level BETWEEN 1 AND 3),
    optional         BOOLEAN NOT NULL DEFAULT false,
    done             BOOLEAN NOT NULL DEFAULT false,
    done_at          TIMESTAMPTZ,
    UNIQUE (plan_id, step_order)
);

CREATE TABLE plan_step_material (
    plan_step_id  BIGINT NOT NULL REFERENCES plan_steps(id) ON DELETE CASCADE,
    material_id   BIGINT NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
    PRIMARY KEY (plan_step_id, material_id)
);

-- Журнал писем EmailNotifier-заглушки (F5).
CREATE TABLE email_outbox (
    id          BIGSERIAL PRIMARY KEY,
    account_id  BIGINT REFERENCES accounts(id) ON DELETE SET NULL,
    to_email    TEXT NOT NULL,
    subject     TEXT NOT NULL,
    body        TEXT NOT NULL,
    kind        TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX email_outbox_created_at_idx ON email_outbox (created_at DESC);

ALTER TABLE statuses                ENABLE ROW LEVEL SECURITY;
ALTER TABLE directions              ENABLE ROW LEVEL SECURITY;
ALTER TABLE interest_areas          ENABLE ROW LEVEL SECURITY;
ALTER TABLE direction_interest_area ENABLE ROW LEVEL SECURITY;
ALTER TABLE skills                  ENABLE ROW LEVEL SECURITY;
ALTER TABLE direction_skill         ENABLE ROW LEVEL SECURITY;
ALTER TABLE skill_prerequisite      ENABLE ROW LEVEL SECURITY;
ALTER TABLE positions               ENABLE ROW LEVEL SECURITY;
ALTER TABLE skill_requirements      ENABLE ROW LEVEL SECURITY;
ALTER TABLE materials               ENABLE ROW LEVEL SECURITY;
ALTER TABLE skill_material          ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_interest_area      ENABLE ROW LEVEL SECURITY;
ALTER TABLE skill_assessments       ENABLE ROW LEVEL SECURITY;
ALTER TABLE assessment_answers      ENABLE ROW LEVEL SECURITY;
ALTER TABLE career_plans            ENABLE ROW LEVEL SECURITY;
ALTER TABLE plan_steps              ENABLE ROW LEVEL SECURITY;
ALTER TABLE plan_step_material      ENABLE ROW LEVEL SECURITY;
ALTER TABLE email_outbox            ENABLE ROW LEVEL SECURITY;
