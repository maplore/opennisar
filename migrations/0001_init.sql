-- OpenNISAR PostgreSQL 17 + PostGIS Schema (Phase 1 Core + H3 + Quorum + Events)
CREATE EXTENSION IF NOT EXISTS postgis;

-- 1. Areas of Interest (config-driven, never hardcoded)
CREATE TABLE IF NOT EXISTS aois (
    id              TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    description     TEXT NOT NULL DEFAULT '',
    geom            GEOMETRY(Polygon, 4326) NOT NULL,
    ref_lon         DOUBLE PRECISION,
    ref_lat         DOUBLE PRECISION,
    ref_radius_m    DOUBLE PRECISION DEFAULT 1500.0,
    config_json     JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_aois_geom ON aois USING GIST (geom);

-- 2. Polygons & H3 Cells (layers meet here — native rasters stay on native grids)
CREATE TABLE IF NOT EXISTS polygons (
    id              TEXT PRIMARY KEY,
    aoi_id          TEXT NOT NULL REFERENCES aois(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    kind            TEXT NOT NULL DEFAULT 'neighbourhood', -- neighbourhood | corridor | h3_res7 | flood_zone | quarry
    h3_index        TEXT,
    geom            GEOMETRY(MultiPolygon, 4326) NOT NULL,
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_polygons_aoi ON polygons (aoi_id);
CREATE INDEX IF NOT EXISTS idx_polygons_geom ON polygons USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_polygons_h3 ON polygons (h3_index) WHERE h3_index IS NOT NULL;

-- 3. Granule Catalog (idempotent, full provenance parsed from filename + metadata)
CREATE TABLE IF NOT EXISTS granules (
    granule_id      TEXT PRIMARY KEY,
    source          TEXT NOT NULL,           -- asf | bhoonidhi | manual_drop
    band            TEXT NOT NULL CHECK (band IN ('L', 'S')),
    product         TEXT NOT NULL CHECK (product IN ('GUNW', 'GOFF', 'GCOV', 'SME2')),
    proc_type       TEXT NOT NULL,           -- PR | UR | OD
    maturity        TEXT NOT NULL,           -- BETA | PROVISIONAL | VALIDATED
    crid            TEXT NOT NULL,
    cycle           INTEGER,
    track           INTEGER NOT NULL,
    direction       TEXT NOT NULL CHECK (direction IN ('A', 'D')),
    frame           INTEGER,
    bandwidth_mode  TEXT,
    polarization    TEXT,
    ref_time        TIMESTAMPTZ NOT NULL,
    sec_time        TIMESTAMPTZ,             -- NULL for single-date products (GCOV, SME2)
    download_url    TEXT,
    s3_url          TEXT,
    size_bytes      BIGINT,
    footprint       GEOMETRY(Polygon, 4326),
    superseded_by   TEXT REFERENCES granules(granule_id),
    ingested_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    raw_meta        JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS idx_granules_lookup ON granules (band, product, track, direction, ref_time);
CREATE INDEX IF NOT EXISTS idx_granules_footprint ON granules USING GIST (footprint);
CREATE INDEX IF NOT EXISTS idx_granules_crid ON granules (crid, maturity, proc_type);

-- 4. Pipeline Runs (reproducible, traceable, rerunnable on reprocessing)
CREATE TABLE IF NOT EXISTS runs (
    run_id          UUID PRIMARY KEY,
    aoi_id          TEXT NOT NULL REFERENCES aois(id) ON DELETE CASCADE,
    layer           TEXT NOT NULL CHECK (layer IN ('displacement', 'coherence', 'offsets', 'backscatter', 'soil_moisture')),
    band            TEXT NOT NULL CHECK (band IN ('L', 'S')),
    track           INTEGER,
    direction       TEXT,
    date_start      TIMESTAMPTZ NOT NULL,
    date_end        TIMESTAMPTZ NOT NULL,
    crids           TEXT[] NOT NULL,
    maturities      TEXT[] NOT NULL,
    proc_types      TEXT[] NOT NULL,
    bandwidth_modes TEXT[] NOT NULL,
    mixed_crid_flag BOOLEAN NOT NULL DEFAULT FALSE,
    mixed_mode_flag BOOLEAN NOT NULL DEFAULT FALSE,
    provisional_flag BOOLEAN NOT NULL DEFAULT FALSE,
    status          TEXT NOT NULL DEFAULT 'running', -- running | completed | failed | superseded
    superseded_by   UUID REFERENCES runs(run_id),
    raster_path     TEXT,
    params_json     JSONB NOT NULL DEFAULT '{}'::jsonb,
    started_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at     TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_runs_aoi_layer ON runs (aoi_id, layer, band, status);

-- 5. Zonal Statistics per Polygon (every row carries full provenance + uncertainty)
CREATE TABLE IF NOT EXISTS zonal_stats (
    id              BIGSERIAL PRIMARY KEY,
    run_id          UUID NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
    polygon_id      TEXT NOT NULL REFERENCES polygons(id) ON DELETE CASCADE,
    aoi_id          TEXT NOT NULL REFERENCES aois(id) ON DELETE CASCADE,
    layer           TEXT NOT NULL,
    band            TEXT NOT NULL CHECK (band IN ('L', 'S')),
    track           INTEGER,
    direction       TEXT,
    date_start      TIMESTAMPTZ NOT NULL,
    date_end        TIMESTAMPTZ NOT NULL,
    crid            TEXT NOT NULL,
    maturity        TEXT NOT NULL,
    proc_type       TEXT NOT NULL,
    metric_name     TEXT NOT NULL,           -- e.g. los_mm, velocity_mm_yr, coh_drop, offset_rng_m, d_db, sm_m3_m3
    mean_val        DOUBLE PRECISION,
    median_val      DOUBLE PRECISION,
    p10_val         DOUBLE PRECISION,
    p90_val         DOUBLE PRECISION,
    std_val         DOUBLE PRECISION,
    uncertainty     DOUBLE PRECISION,
    valid_px        INTEGER NOT NULL DEFAULT 0,
    total_px        INTEGER NOT NULL DEFAULT 0,
    valid_share     DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    flags           TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[], -- e.g. PROVISIONAL, MIXED_CRID, GAP, JUMP, PERSISTENT_CHANGE
    confidence      DOUBLE PRECISION,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_zonal_stats_query ON zonal_stats (aoi_id, layer, band, polygon_id, date_end);
CREATE INDEX IF NOT EXISTS idx_zonal_stats_run ON zonal_stats (run_id);

-- 6. Event Mode Tracking (Phase 7: USGS PAGER Orange/Red -> UR -> PR supersession)
CREATE TABLE IF NOT EXISTS event_alerts (
    event_id        TEXT PRIMARY KEY,        -- USGS event ID
    title           TEXT NOT NULL,
    pager_level     TEXT NOT NULL,           -- orange | red
    magnitude       DOUBLE PRECISION,
    event_time      TIMESTAMPTZ NOT NULL,
    geom            GEOMETRY(Point, 4326) NOT NULL,
    ur_run_id       UUID REFERENCES runs(run_id),
    pr_run_id       UUID REFERENCES runs(run_id),
    status          TEXT NOT NULL DEFAULT 'detected', -- detected | ur_processed | pr_superseded
    archived_paths  JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. Stage C Ready: H3 Work Units & 3-Node Quorum Submissions
CREATE TABLE IF NOT EXISTS work_units (
    work_unit_id    TEXT PRIMARY KEY,
    h3_index        TEXT NOT NULL,
    aoi_id          TEXT REFERENCES aois(id) ON DELETE SET NULL,
    layer           TEXT NOT NULL,
    band            TEXT NOT NULL CHECK (band IN ('L', 'S')),
    granule_ids     TEXT[] NOT NULL,
    patch_url       TEXT,
    quorum_target   INTEGER NOT NULL DEFAULT 3,
    quorum_required INTEGER NOT NULL DEFAULT 2,
    status          TEXT NOT NULL DEFAULT 'queued', -- queued | verifying | committed | rejected
    committed_json  JSONB,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    committed_at    TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_work_units_h3 ON work_units (h3_index, layer, status);
