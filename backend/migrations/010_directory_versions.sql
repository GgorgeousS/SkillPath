CREATE TABLE directory_drafts (
    id BIGSERIAL PRIMARY KEY,
    entity_type TEXT NOT NULL CHECK (entity_type IN ('direction', 'skill', 'area', 'material')),
    entity_key TEXT NOT NULL,
    data JSONB NOT NULL,
    base_revision TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    author_id BIGINT REFERENCES accounts(id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (entity_type, entity_key)
);

CREATE TABLE direction_versions (
    id BIGSERIAL PRIMARY KEY,
    direction_id BIGINT NOT NULL REFERENCES directions(id),
    version INTEGER NOT NULL,
    content JSONB NOT NULL,
    published_by BIGINT REFERENCES accounts(id) ON DELETE SET NULL,
    published_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (direction_id, version)
);

CREATE FUNCTION directory_snapshot(direction BIGINT) RETURNS JSONB LANGUAGE SQL STABLE AS $$
    SELECT jsonb_build_object(
        'direction', to_jsonb(d),
        'skills', COALESCE((SELECT jsonb_agg(to_jsonb(k) ORDER BY k.id) FROM skills k
            JOIN direction_skill ds ON ds.skill_id = k.id WHERE ds.direction_id = d.id), '[]'::jsonb),
        'positions', COALESCE((SELECT jsonb_agg(to_jsonb(p) ORDER BY p.id)
            FROM positions p WHERE p.direction_id = d.id), '[]'::jsonb),
        'requirements', COALESCE((SELECT jsonb_agg(to_jsonb(r) ORDER BY r.id) FROM skill_requirements r
            JOIN positions p ON p.id = r.position_id WHERE p.direction_id = d.id), '[]'::jsonb),
        'prerequisites', COALESCE((SELECT jsonb_agg(to_jsonb(sp) ORDER BY sp.skill_id, sp.prerequisite_id)
            FROM skill_prerequisite sp JOIN direction_skill ds ON ds.skill_id = sp.skill_id
            WHERE ds.direction_id = d.id), '[]'::jsonb),
        'areas', COALESCE((SELECT jsonb_agg(to_jsonb(a) ORDER BY a.id) FROM interest_areas a
            JOIN direction_interest_area da ON da.interest_area_id = a.id WHERE da.direction_id = d.id), '[]'::jsonb),
        'materials', COALESCE((SELECT jsonb_agg(to_jsonb(m) ORDER BY m.id) FROM materials m WHERE m.id IN (
            SELECT sm.material_id FROM skill_material sm JOIN direction_skill ds ON ds.skill_id = sm.skill_id
            WHERE ds.direction_id = d.id)), '[]'::jsonb),
        'skill_materials', COALESCE((SELECT jsonb_agg(to_jsonb(sm) ORDER BY sm.skill_id, sm.material_id)
            FROM skill_material sm JOIN direction_skill ds ON ds.skill_id = sm.skill_id
            WHERE ds.direction_id = d.id), '[]'::jsonb)
    ) FROM directions d WHERE d.id = direction
$$;

INSERT INTO direction_versions (direction_id, version, content)
    SELECT id, version, directory_snapshot(id) FROM directions;

ALTER TABLE directory_drafts ENABLE ROW LEVEL SECURITY;
ALTER TABLE direction_versions ENABLE ROW LEVEL SECURITY;
