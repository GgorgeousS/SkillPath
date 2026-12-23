-- Сохраняем требования Мидла, усиливаем ключевые навыки конкретного направления.
WITH focus(code, skills) AS (VALUES
    ('frontend', ARRAY['typescript','state','fetests','fperf','websec','a11y','api']),
    ('backend', ARRAY['architecture','concurrency','queues','caching','autotests','logging','orm']),
    ('qa', ARRAY['autotests','api','sql','smoke','perftest','postman','sdlc']),
    ('uiux', ARRAY['uxresearch','usabilitytest','designsystems','a11ydesign','ia','handoff']),
    ('data-analyst', ARRAY['statistics','hypotheses','abtesting','etl','pandas','storytelling','cohorts']),
    ('devops', ARRAY['sre','backups','iac','kubernetes','cicd','monitoring','infrasec']),
    ('mobile', ARRAY['mvvm','roomdb','mobileperf','mobiletest','mobileui','mobiledata','publish']),
    ('cybersecurity', ARRAY['incident','iam','siem','threats','hardening','cloudsec','tls'])
), added AS (
    INSERT INTO positions (direction_id, code, title)
    SELECT d.id, 'senior', 'Сеньор' FROM directions d JOIN focus f ON f.code=d.code
    JOIN positions m ON m.direction_id=d.id AND m.code='middle'
    ON CONFLICT (direction_id, code) DO NOTHING
    RETURNING id, direction_id
), bumped AS (
    UPDATE directions SET version=version+1 WHERE id IN (SELECT direction_id FROM added)
    RETURNING id, code
)
INSERT INTO skill_requirements (position_id, skill_id, required_level, mandatory)
SELECT a.id, k.id, CASE WHEN k.code=ANY(f.skills) THEN 3 ELSE r.required_level END,
       r.mandatory OR k.code=ANY(f.skills)
FROM added a JOIN bumped d ON d.id=a.direction_id JOIN focus f ON f.code=d.code
JOIN positions m ON m.direction_id=d.id AND m.code='middle'
JOIN skill_requirements r ON r.position_id=m.id JOIN skills k ON k.id=r.skill_id;

INSERT INTO direction_versions (direction_id, version, content)
SELECT d.id, d.version, directory_snapshot(d.id)
FROM directions d JOIN positions p ON p.direction_id=d.id AND p.code='senior'
ON CONFLICT (direction_id, version) DO NOTHING;
