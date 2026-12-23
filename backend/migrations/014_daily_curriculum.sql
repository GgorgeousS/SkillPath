-- Версия наполнения ежедневного плана: обновление оставшихся заданий выполняется однократно.
ALTER TABLE career_plans ADD COLUMN daily_curriculum_version SMALLINT NOT NULL DEFAULT 0;
