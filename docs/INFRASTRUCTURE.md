# OpenNISAR — Infrastructure & Isolation Specification (`studio-nisar`)

## 1. Execution Host & Strict Isolation

All OpenNISAR compute, raster subsets, build artifacts, and PostGIS storage run exclusively on **`studio-01`** (16 vCPU AMD EPYC-Rome, 62 GiB RAM, 1 TB NVMe, Debian 13 trixie, Tailscale-only UFW) inside a dedicated, isolated Docker Compose stack named **`studio-nisar`**.

- **Zero conflict with `studio-01` media studios:**
  - Never touches `/srv/studio/properties/`, `caddy.service`, or `studio-render.slice`.
  - All files live strictly under `/srv/studio-nisar/`.
  - **Hard cgroup resource caps:**
    - `studio-nisar` (Rust/GDAL/HDF5 compute): `cpus: 8.0`, `mem_limit: 20g`.
    - `studio-nisar-db` (PostgreSQL 17 + PostGIS 3.5): `cpus: 4.0`, `mem_limit: 8g`.
    - Together capped at 12 cores / 28 GiB RAM peak, guaranteeing at least 4+ cores and 34+ GiB RAM free for host services at all times.
- **Zero exposed host ports (UFW Tailscale-only compliance):**
  - `studio-nisar` and `studio-nisar-db` communicate exclusively over the private Docker bridge network `studio-nisar-net`.
  - Neither container publishes ports to `0.0.0.0`.
- **Zero local Mac storage:**
  - All source builds (`/target`), AOI subsets (`/data`), ephemeral downloads (`/scratch`), and PostGIS data (`/pgdata`) stay on `studio-01` NVMe (`956 GiB` free).

## 2. Directory & Volume Layout (`/srv/studio-nisar/`)

```text
/srv/studio-nisar/
├── .env                # chmod 600, OUTSIDE git repo (EARTHDATA_TOKEN, POSTGRES_*, DATABASE_URL)
├── repo/               # Git clone of private maplore/opennisar  -> mounted at /workspace
├── data/
│   ├── scenes/         # Optional local reference granules       -> mounted at /data/scenes
│   └── subsets/        # Native-grid AOI COGs/Zarrs + H3 patches -> mounted at /data/subsets
├── scratch/            # Ephemeral download -> subset -> delete  -> mounted at /scratch
├── target/             # Cargo build artifacts                   -> mounted at /target
└── pgdata/             # Persistent PostgreSQL 17 + PostGIS data -> mounted at /var/lib/postgresql/data
```

## 3. Parent Linkage to Maplore (BB)

- **`studio-01` (`studio-nisar`)** is the sole source of truth for NISAR ingestion, 5-layer scientific processing, native-grid subsets, PostGIS/H3 zonal statistics, and Event Mode archives.
- **`bb-seraph` (Maplore parent web/edge host)** holds **no** NISAR raw granules, build artifacts, or heavy processing. Its only relationship to OpenNISAR is parent brand/domain linkage (`maplore.in`, and later serving lightweight read-only MCP/API aggregates over authenticated Tailscale proxy or periodic summary sync once Stage B launches).

## 4. Credential & Security Policy

- `EARTHDATA_TOKEN` is read solely from the `EARTHDATA_TOKEN` environment variable or `/srv/studio-nisar/.env` (never committed, never printed or logged).
- Startup token check decodes JWT `exp` and verifies live endpoint acceptance; expired or invalid tokens fail loudly with exit code != 0.
- `BHOONIDHI_*` credentials (Phase 8) follow the exact same `.env` isolation rule.
- ASF `303` redirects to signed CloudFront URLs strip `Authorization: Bearer` on the CDN hop so tokens are never leaked to third-party/CDN origins.
