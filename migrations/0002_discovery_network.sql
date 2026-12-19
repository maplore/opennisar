-- OpenNISAR Planetary Discovery Network Schema (M1 Integration)
-- Adds 12-day Cycles, 5 Mission types, Blind Birdies, Tiered ONR-Scout investigations,
-- Human Web Reader votes, Steward Signoffs, Citable Findings, and Non-Transferable Reputation.

CREATE TABLE IF NOT EXISTS cycles (
    cycle_id            TEXT PRIMARY KEY,          -- e.g. '2026-C01'
    cycle_number        INTEGER NOT NULL,
    date_start          TIMESTAMPTZ NOT NULL,
    date_end            TIMESTAMPTZ NOT NULL,
    land_area_km2_total DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    land_area_km2_read  DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    status              TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'closed')),
    report_url          TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS missions (
    mission_id          TEXT PRIMARY KEY,          -- e.g. 'himalaya-watch'
    title               TEXT NOT NULL,
    mission_type        TEXT NOT NULL CHECK (mission_type IN ('standing', 'campaign', 'scramble', 'hindcast', 'bounty')),
    domain              TEXT NOT NULL,             -- e.g. 'geohazard', 'cryosphere', 'biosphere', 'urban'
    named_recipient     TEXT,                      -- required for scramble/hazard missions
    active              BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS birdies (
    birdie_id           TEXT PRIMARY KEY,
    mission_id          TEXT REFERENCES missions(mission_id) ON DELETE SET NULL,
    domain              TEXT NOT NULL,
    h3_index            TEXT NOT NULL,
    expected_anomaly    BOOLEAN NOT NULL,          -- true = known failure/event, false = known stable slope
    expected_metric     DOUBLE PRECISION,
    source_label        TEXT NOT NULL,             -- e.g. 'hindcast:bhote_koshi_2026' or 'synthetic:slip_v1'
    active              BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE work_units
    ADD COLUMN IF NOT EXISTS cycle_id TEXT REFERENCES cycles(cycle_id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS mission_id TEXT REFERENCES missions(mission_id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS is_birdie BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS birdie_id TEXT REFERENCES birdies(birdie_id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS ladder_stage TEXT NOT NULL DEFAULT 'queued'
        CHECK (ladder_stage IN ('queued', 'flagged', 'candidate', 'corroborated', 'confirmed', 'acted_on', 'rejected'));

CREATE INDEX IF NOT EXISTS idx_work_units_ladder ON work_units (mission_id, cycle_id, ladder_stage);

CREATE TABLE IF NOT EXISTS scout_investigations (
    investigation_id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    work_unit_id        TEXT NOT NULL REFERENCES work_units(work_unit_id) ON DELETE CASCADE,
    scout_id            TEXT NOT NULL,
    loadout_id          TEXT NOT NULL,             -- e.g. 'qwen2.5-vl-32b:sar-v1'
    model_tier          TEXT NOT NULL CHECK (model_tier IN ('tier1_physics', 'tier2_open_moa', 'tier3_frontier')),
    verdict             TEXT NOT NULL CHECK (verdict IN ('kill_false_positive', 'promote_candidate', 'uncertain')),
    explanation         TEXT NOT NULL,
    tool_trace_json     JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS reader_votes (
    vote_id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    work_unit_id        TEXT NOT NULL REFERENCES work_units(work_unit_id) ON DELETE CASCADE,
    reader_id           TEXT NOT NULL,
    confirmed           BOOLEAN NOT NULL,
    label               TEXT NOT NULL DEFAULT 'anomaly',
    trust_weight        DOUBLE PRECISION NOT NULL DEFAULT 0.5,
    note                TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (work_unit_id, reader_id)
);

CREATE TABLE IF NOT EXISTS findings (
    finding_id          TEXT PRIMARY KEY,          -- citable ID e.g. 'ONR-2026-C01-0001'
    work_unit_id        TEXT NOT NULL REFERENCES work_units(work_unit_id) ON DELETE RESTRICT,
    cycle_id            TEXT REFERENCES cycles(cycle_id) ON DELETE SET NULL,
    mission_id          TEXT REFERENCES missions(mission_id) ON DELETE SET NULL,
    steward_id          TEXT NOT NULL,
    summary             TEXT NOT NULL,
    credits_json        JSONB NOT NULL DEFAULT '[]'::jsonb,
    acted_on_by         TEXT,
    acted_on_at         TIMESTAMPTZ,
    confirmed_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS reputation (
    actor_id            TEXT NOT NULL,             -- user, node, or agent loadout ID
    role                TEXT NOT NULL CHECK (role IN ('node', 'scout', 'reader', 'witness', 'toolsmith')),
    domain              TEXT NOT NULL,
    ladder_points       BIGINT NOT NULL DEFAULT 0,
    quiet_cells_read    BIGINT NOT NULL DEFAULT 0,
    birdie_correct      INTEGER NOT NULL DEFAULT 0,
    birdie_total        INTEGER NOT NULL DEFAULT 0,
    trust_weight        DOUBLE PRECISION NOT NULL DEFAULT 0.50 CHECK (trust_weight >= 0.10 AND trust_weight <= 1.00),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (actor_id, role, domain)
);

-- Seed initial Cycle 01 and Himalaya Watch + Hindcast 01 missions
INSERT INTO cycles (cycle_id, cycle_number, date_start, date_end, land_area_km2_total, land_area_km2_read, status)
VALUES ('2026-C01', 1, '2026-12-07T00:00:00Z', '2026-12-19T00:00:00Z', 600000.0, 21.65, 'active')
ON CONFLICT (cycle_id) DO NOTHING;

INSERT INTO missions (mission_id, title, mission_type, domain, named_recipient)
VALUES
    ('himalaya-watch', 'Himalaya Watch — 25,000+ Glaciers & Unstable Slopes', 'standing', 'geohazard', 'Pending Partner Lab Co-Sign'),
    ('hindcast-bhote-koshi', 'Hindcast 01 — Bhote Koshi / Rasuwa 2026 Avalanche', 'hindcast', 'geohazard', 'Open Scientific Benchmark')
ON CONFLICT (mission_id) DO NOTHING;
