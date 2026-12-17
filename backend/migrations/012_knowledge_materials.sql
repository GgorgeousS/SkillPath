ALTER TABLE materials
    ADD COLUMN language TEXT CHECK (char_length(btrim(language)) BETWEEN 1 AND 40),
    ADD COLUMN duration_minutes INTEGER CHECK (duration_minutes > 0);

CREATE TABLE favorite_materials (
    account_id BIGINT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    material_id BIGINT NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
    PRIMARY KEY (account_id, material_id)
);
CREATE INDEX favorite_materials_material_idx ON favorite_materials (material_id);
ALTER TABLE favorite_materials ENABLE ROW LEVEL SECURITY;
