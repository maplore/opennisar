use crate::config::AoiConfig;
use crate::error::Result;
use crate::provenance::{GranuleRecord, SeriesProvenance};
use crate::stats::ZonalSummary;
use chrono::{DateTime, Utc};
use sqlx::postgres::PgPoolOptions;
use sqlx::PgPool;
use uuid::Uuid;

#[derive(Clone)]
pub struct PgStore {
    pool: PgPool,
}

#[derive(Debug, Clone, sqlx::FromRow)]
pub struct CatalogSummaryRow {
    pub product: String,
    pub maturity: String,
    pub track: i32,
    pub direction: String,
    pub count: i64,
}

pub struct RunInsert<'a> {
    pub run_id: Uuid,
    pub aoi_id: &'a str,
    pub layer: &'a str,
    pub track: Option<i32>,
    pub direction: Option<&'a str>,
    pub prov: &'a SeriesProvenance,
    pub raster_path: Option<&'a str>,
    pub params: serde_json::Value,
}

pub struct ZonalStatInsert<'a> {
    pub run_id: Uuid,
    pub polygon_id: &'a str,
    pub aoi_id: &'a str,
    pub layer: &'a str,
    pub band: &'a str,
    pub track: Option<i32>,
    pub direction: Option<&'a str>,
    pub date_start: DateTime<Utc>,
    pub date_end: DateTime<Utc>,
    pub crid: &'a str,
    pub maturity: &'a str,
    pub proc_type: &'a str,
    pub metric_name: &'a str,
    pub summary: ZonalSummary,
    pub uncertainty: Option<f64>,
    pub flags: &'a [String],
    pub confidence: Option<f64>,
}

impl PgStore {
    pub async fn connect(database_url: &str) -> Result<Self> {
        let pool = PgPoolOptions::new()
            .max_connections(8)
            .connect(database_url)
            .await?;
        Ok(Self { pool })
    }

    pub fn pool(&self) -> &PgPool {
        &self.pool
    }

    pub async fn upsert_aoi(&self, aoi: &AoiConfig) -> Result<()> {
        let wkt = aoi.bbox_wkt();
        let ref_lon = aoi.reference.as_ref().map(|r| r.lon);
        let ref_lat = aoi.reference.as_ref().map(|r| r.lat);
        let ref_radius = aoi.reference.as_ref().map(|r| r.radius_m).unwrap_or(1500.0);
        let cfg_json = serde_json::to_value(aoi).unwrap_or_default();

        sqlx::query(
            r#"
            INSERT INTO aois (id, name, description, geom, ref_lon, ref_lat, ref_radius_m, config_json, updated_at)
            VALUES ($1, $2, $3, ST_GeomFromText($4, 4326), $5, $6, $7, $8, NOW())
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name,
                description = EXCLUDED.description,
                geom = EXCLUDED.geom,
                ref_lon = EXCLUDED.ref_lon,
                ref_lat = EXCLUDED.ref_lat,
                ref_radius_m = EXCLUDED.ref_radius_m,
                config_json = EXCLUDED.config_json,
                updated_at = NOW()
            "#,
        )
        .bind(&aoi.id)
        .bind(&aoi.name)
        .bind(&aoi.description)
        .bind(&wkt)
        .bind(ref_lon)
        .bind(ref_lat)
        .bind(ref_radius)
        .bind(cfg_json)
        .execute(&self.pool)
        .await?;

        // Ensure a default AOI-level polygon exists so zonal stats work immediately even before
        // custom neighbourhood GeoJSON polygons are added.
        let poly_id = format!("{}_aoi", aoi.id);
        sqlx::query(
            r#"
            INSERT INTO polygons (id, aoi_id, name, kind, geom)
            VALUES ($1, $2, $3, 'aoi_bbox', ST_Multi(ST_GeomFromText($4, 4326)))
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name,
                geom = EXCLUDED.geom
            "#,
        )
        .bind(&poly_id)
        .bind(&aoi.id)
        .bind(&aoi.name)
        .bind(&wkt)
        .execute(&self.pool)
        .await?;

        Ok(())
    }

    pub async fn upsert_granules(&self, granules: &[GranuleRecord]) -> Result<usize> {
        let mut upserted = 0usize;
        for g in granules {
            sqlx::query(
                r#"
                INSERT INTO granules (
                    granule_id, source, band, product, proc_type, maturity, crid,
                    cycle, track, direction, frame, bandwidth_mode, polarization,
                    ref_time, sec_time, download_url, s3_url, size_bytes, footprint, raw_meta
                )
                VALUES (
                    $1, $2, $3, $4, $5, $6, $7,
                    $8, $9, $10, $11, $12, $13,
                    $14, $15, $16, $17, $18,
                    CASE WHEN $19 IS NOT NULL THEN ST_GeomFromText($19, 4326) ELSE NULL END,
                    $20
                )
                ON CONFLICT (granule_id) DO UPDATE SET
                    maturity = EXCLUDED.maturity,
                    crid = EXCLUDED.crid,
                    download_url = COALESCE(EXCLUDED.download_url, granules.download_url),
                    s3_url = COALESCE(EXCLUDED.s3_url, granules.s3_url),
                    size_bytes = COALESCE(EXCLUDED.size_bytes, granules.size_bytes),
                    footprint = COALESCE(EXCLUDED.footprint, granules.footprint),
                    raw_meta = EXCLUDED.raw_meta
                "#,
            )
            .bind(&g.granule_id)
            .bind(&g.source)
            .bind(g.band.as_str())
            .bind(g.product.as_str())
            .bind(&g.proc_type)
            .bind(g.maturity.as_str())
            .bind(&g.crid)
            .bind(g.cycle)
            .bind(g.track)
            .bind(g.direction.as_str())
            .bind(g.frame)
            .bind(&g.bandwidth_mode)
            .bind(&g.polarization)
            .bind(g.ref_time)
            .bind(g.sec_time)
            .bind(&g.download_url)
            .bind(&g.s3_url)
            .bind(g.size_bytes)
            .bind(&g.footprint_wkt)
            .bind(&g.raw_meta)
            .execute(&self.pool)
            .await?;
            upserted += 1;
        }
        Ok(upserted)
    }

    pub async fn catalog_summary_for_aoi(&self, aoi_id: &str) -> Result<Vec<CatalogSummaryRow>> {
        let rows = sqlx::query_as::<_, CatalogSummaryRow>(
            r#"
            SELECT g.product, g.maturity, g.track, g.direction, COUNT(*)::bigint AS count
            FROM granules g
            JOIN aois a ON a.id = $1
            WHERE g.footprint IS NOT NULL AND ST_Intersects(g.footprint, a.geom)
            GROUP BY g.product, g.maturity, g.track, g.direction
            ORDER BY g.product, count DESC, g.track
            "#,
        )
        .bind(aoi_id)
        .fetch_all(&self.pool)
        .await?;
        Ok(rows)
    }

    pub async fn insert_run(&self, run: &RunInsert<'_>) -> Result<()> {
        sqlx::query(
            r#"
            INSERT INTO runs (
                run_id, aoi_id, layer, band, track, direction,
                date_start, date_end, crids, maturities, proc_types, bandwidth_modes,
                mixed_crid_flag, mixed_mode_flag, provisional_flag, status, raster_path, params_json
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, 'running', $16, $17)
            "#,
        )
        .bind(run.run_id)
        .bind(run.aoi_id)
        .bind(run.layer)
        .bind(run.prov.band.as_str())
        .bind(run.track)
        .bind(run.direction)
        .bind(run.prov.date_start)
        .bind(run.prov.date_end)
        .bind(&run.prov.crids)
        .bind(&run.prov.maturities)
        .bind(&run.prov.proc_types)
        .bind(&run.prov.bandwidth_modes)
        .bind(run.prov.mixed_crid_flag)
        .bind(run.prov.mixed_mode_flag)
        .bind(run.prov.provisional_flag)
        .bind(run.raster_path)
        .bind(&run.params)
        .execute(&self.pool)
        .await?;
        Ok(())
    }

    pub async fn insert_zonal_stat(&self, row: &ZonalStatInsert<'_>) -> Result<()> {
        sqlx::query(
            r#"
            INSERT INTO zonal_stats (
                run_id, polygon_id, aoi_id, layer, band, track, direction,
                date_start, date_end, crid, maturity, proc_type, metric_name,
                mean_val, median_val, p10_val, p90_val, std_val, uncertainty,
                valid_px, total_px, valid_share, flags, confidence
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7,
                $8, $9, $10, $11, $12, $13,
                $14, $15, $16, $17, $18, $19,
                $20, $21, $22, $23, $24
            )
            "#,
        )
        .bind(row.run_id)
        .bind(row.polygon_id)
        .bind(row.aoi_id)
        .bind(row.layer)
        .bind(row.band)
        .bind(row.track)
        .bind(row.direction)
        .bind(row.date_start)
        .bind(row.date_end)
        .bind(row.crid)
        .bind(row.maturity)
        .bind(row.proc_type)
        .bind(row.metric_name)
        .bind(row.summary.mean)
        .bind(row.summary.median)
        .bind(row.summary.p10)
        .bind(row.summary.p90)
        .bind(row.summary.std)
        .bind(row.uncertainty)
        .bind(row.summary.valid_px as i32)
        .bind(row.summary.total_px as i32)
        .bind(row.summary.valid_share)
        .bind(row.flags)
        .bind(row.confidence)
        .execute(&self.pool)
        .await?;
        Ok(())
    }
}
