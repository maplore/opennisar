mod velocity_stack;
mod stream_scan;
use anyhow::{Context, Result};
use chrono::{NaiveDate, Utc};
use clap::{Parser, Subcommand};
use opennisar_core::auth::EarthdataToken;
use opennisar_core::catalog::asf::AsfSource;
use opennisar_core::catalog::drop_folder::ManualDropSource;
use opennisar_core::catalog::{CatalogQuery, SourceAdapter};
use opennisar_core::config::AoiConfig;
use opennisar_core::db::PgStore;
use opennisar_core::events::poll_usgs_pager_alerts;
use opennisar_core::provenance::{Band, Product};
use std::path::PathBuf;
use tracing::info;

#[derive(Parser)]
#[command(name = "opennisar", version, about = "OpenNISAR (ONR-CORE) L-band & S-band SAR processing CLI")]
struct Cli {
    #[arg(long, env = "OPENNISAR_ENV_FILE")]
    env_file: Option<PathBuf>,

    #[arg(long, env = "DATABASE_URL")]
    database_url: Option<String>,

    #[arg(long, default_value = "aois")]
    aois_dir: PathBuf,

    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// Validate EARTHDATA_TOKEN expiry and test live NASA CMR bearer auth
    CheckAuth,

    /// Manage AOI configurations in PostGIS
    Aoi {
        #[command(subcommand)]
        action: AoiAction,
    },

    /// Sync or query NISAR granule catalog in PostGIS
    Catalog {
        #[command(subcommand)]
        action: CatalogAction,
    },

    /// ONR-RAPID: Poll USGS PAGER orange/red alerts for Urgent Response triggers
    Event {
        #[command(subcommand)]
        action: EventAction,
    },

    /// Stream wide-sweep 65 km x 43 km Dual-Pol (HHHH+HVHV) GCOV plates (1080x720)
    DualpolPlates {
        #[arg(long)]
        manifest: PathBuf,
        #[arg(long, default_value = "2026-10-20")]
        start: String,
        #[arg(long, default_value = "2026-12-21")]
        end: String,
        #[arg(long, default_value_t = 6)]
        concurrency: usize,
    },

    /// Stream native 20 m GCOV HHHH widescreen silver-halide radar plates (960x640)
    GcovPlates {
        #[arg(long)]
        manifest: PathBuf,
        #[arg(long, default_value = "2026-10-20")]
        start: String,
        #[arg(long, default_value = "2026-12-20")]
        end: String,
        #[arg(long, default_value_t = 8)]
        concurrency: usize,
        #[arg(long, default_value_t = false)]
        update_if_newer: bool,
    },

    /// Stream 5 Himalayan hazard corridors live over HTTPS Byte-Range (zero multi-GB downloads)
    StreamScan {
        #[arg(long, default_value = "2026-07-01")]
        start: String,
        #[arg(long, default_value = "2026-12-20")]
        end: String,
        #[arg(long)]
        out: Option<PathBuf>,
        #[arg(long)]
        manifest: Option<PathBuf>,
        #[arg(long, default_value_t = 6)]
        concurrency: usize,
        #[arg(long, default_value_t = false)]
        update_if_newer: bool,
    },

    /// Concurrent full-bbox sequential GUNW velocity stack with iono, connected-component, water/swath mask & 2D planar deramp
    BboxStack {
        #[arg(long)] site_id: String,
        #[arg(long)] name: String,
        /// Bounding box as w,s,e,n (WGS84 degrees)
        #[arg(long, allow_hyphen_values = true)] bbox: String,
        /// Optional stable reference area bbox as w,s,e,n (WGS84 degrees)
        #[arg(long, allow_hyphen_values = true)] ref_bbox: Option<String>,
        #[arg(long)] track: Option<i32>,
        #[arg(long)] frame: Option<i32>,
        #[arg(long, default_value = "2025-11-01")] start: String,
        #[arg(long, default_value = "2026-12-26")] end: String,
        #[arg(long, default_value_t = false)] include_provisional: bool,
        #[arg(long, default_value_t = 0.30)] min_coh: f32,
        #[arg(long, default_value_t = 0.50)] min_mean_coh: f32,
        #[arg(long, default_value = "broad")] deramp_mode: String,
        #[arg(long, default_value_t = 14.0)] max_pair_rms_mm: f64,
        #[arg(long, default_value_t = 90.0)] max_pair_step_mm: f32,
        #[arg(long, default_value_t = 8)] concurrency: usize,
        #[arg(long)] out_prefix: PathBuf,
    },

    /// Stream cryosphere GOFF pixel-offset magnitude (metres) with vector deramp, SNR gate & bedrock noise floor
    GoffBbox {
        #[arg(long)] site_id: String,
        #[arg(long)] name: String,
        /// Bounding box as w,s,e,n (WGS84 degrees)
        #[arg(long, allow_hyphen_values = true)] bbox: String,
        #[arg(long, default_value = "2026-06-17")] start: String,
        #[arg(long, default_value = "2026-12-26")] end: String,
        #[arg(long, default_value_t = true)] include_provisional: bool,
        #[arg(long, default_value_t = 2.0)] high_offset_thresh_m: f32,
        #[arg(long)] out_prefix: PathBuf,
    },

    /// Multi-pass GUNW velocity stack (mm/yr) over HTTPS Byte-Range
    VelocityStack {
        #[arg(long)] site_id: String,
        #[arg(long)] name: String,
        #[arg(long, allow_hyphen_values = true)] lat: f64,
        #[arg(long, allow_hyphen_values = true)] lon: f64,
        #[arg(long, default_value = "2026-10-01")] start: String,
        #[arg(long, default_value = "2026-12-20")] end: String,
        #[arg(long, default_value_t = 4)] max_pairs: usize,
    },

    /// Like-for-like GCOV backscatter change (dB) over HTTPS Byte-Range
    GcovDiff {
        #[arg(long)] site_id: String,
        #[arg(long)] name: String,
        #[arg(long, allow_hyphen_values = true)] lat: f64,
        #[arg(long, allow_hyphen_values = true)] lon: f64,
        #[arg(long, default_value = "2026-08-01")] start: String,
        #[arg(long, default_value = "2026-12-20")] end: String,
    },

    /// Native 20 m wrapped interferogram coherence stream over HTTPS Byte-Range
    Wrapped20m {
        #[arg(long)] site_id: String,
        #[arg(long)] name: String,
        #[arg(long, allow_hyphen_values = true)] lat: f64,
        #[arg(long, allow_hyphen_values = true)] lon: f64,
        #[arg(long, default_value = "2026-10-01")] start: String,
        #[arg(long, default_value = "2026-12-20")] end: String,
    },

    /// Rebuild any AOI, layer, and band end-to-end (config-driven)
    Run {
        #[arg(long)]
        aoi: String,

        /// Layer: all | displacement | coherence | offsets | backscatter | soil_moisture | cross_band
        #[arg(long, default_value = "all")]
        layer: String,

        /// Radar band: L or S
        #[arg(long, default_value = "L")]
        band: String,

        /// Disable ionosphere correction (for A/B testing L-band iono impact)
        #[arg(long, default_value_t = false)]
        no_iono: bool,

        /// Disable troposphere correction
        #[arg(long, default_value_t = false)]
        no_tropo: bool,

        /// Disable solid Earth tide correction
        #[arg(long, default_value_t = false)]
        no_tide: bool,
    },
    /// Validate multi-pass NISAR LOS displacements against permanent GNSS (.tenv3 or CSV, ISO/TS 19159-3)
    ValidateGnss {
        /// Path to Nevada Geodetic Lab .tenv3 or generic CSV (date_iso,east_m,north_m,up_m)
        #[arg(long)]
        gnss: PathBuf,
        /// Path to NISAR LOS CSV (date_iso,los_mm)
        #[arg(long)]
        nisar: PathBuf,
        /// Permanent GNSS station identifier (e.g. RITE, IISC, LCK4)
        #[arg(long, default_value = "STATION")]
        station: String,
        /// OpenNISAR corridor identifier
        #[arg(long, default_value = "custom")]
        corridor: String,
        /// Radar incidence angle in degrees (NISAR L-band nominal ~38 deg)
        #[arg(long, default_value_t = 38.0)]
        incidence_deg: f64,
        /// Spacecraft track heading in degrees clockwise from North (ascending ~ -12 deg)
        #[arg(long, default_value_t = -12.0)]
        heading_deg: f64,
        /// Radar look side: left (NISAR) or right (Sentinel-1/ALOS)
        #[arg(long, default_value = "left")]
        look: String,
        /// Maximum allowed calendar day gap between NISAR and GNSS epochs
        #[arg(long, default_value_t = 3)]
        max_day_gap: i64,
        /// ISO/TS 19159-3 RMS pass threshold in mm
        #[arg(long, default_value_t = 10.0)]
        max_rms_mm: f64,
        /// Optional path to write JSON validation receipt
        #[arg(long)]
        out: Option<PathBuf>,
    },
}

#[derive(Subcommand)]
enum AoiAction {
    Sync,
}

#[derive(Subcommand)]
enum CatalogAction {
    Sync {
        #[arg(long)]
        aoi: String,

        #[arg(long, default_value = "L")]
        band: String,

        #[arg(long, default_value = "GUNW,GOFF,GCOV,SME2")]
        products: String,

        /// Optional local drop-folder for S-band (NISAR_S2_*) or offline L-band granules
        #[arg(long)]
        drop_dir: Option<PathBuf>,

        #[arg(long, default_value_t = false)]
        primary_tracks_only: bool,
    },
    Summary {
        #[arg(long)]
        aoi: String,
    },
}

#[derive(Subcommand)]
enum EventAction {
    /// Poll live USGS significant_month feed for PAGER orange/red alerts
    Poll,
}

fn parse_opt_date(s: Option<&str>, end_of_day: bool) -> Option<chrono::DateTime<Utc>> {
    let raw = s?;
    let d = NaiveDate::parse_from_str(raw, "%Y-%m-%d").ok()?;
    let ndt = if end_of_day {
        d.and_hms_opt(23, 59, 59)?
    } else {
        d.and_hms_opt(0, 0, 0)?
    };
    Some(chrono::DateTime::from_naive_utc_and_offset(ndt, Utc))
}

#[tokio::main]
async fn main() -> Result<()> {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| "opennisar=info,opennisar_core=info".into()),
        )
        .init();

    let cli = Cli::parse();

    match cli.command {
        Commands::CheckAuth => {
            let token = EarthdataToken::load(cli.env_file.as_deref())?;
            let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
            token.verify_live(&client).await?;
            println!(
                "EARTHDATA_TOKEN OK | uid={} | expires_at={} ({:.1} days remaining)",
                token.uid,
                token.expires_at,
                token.days_remaining(Utc::now())
            );
        }
        Commands::Aoi { action: AoiAction::Sync } => {
            let db_url = cli.database_url.context("DATABASE_URL is required")?;
            let store = PgStore::connect(&db_url).await?;
            let aois = AoiConfig::load_all_from_dir(&cli.aois_dir)?;
            for aoi in &aois {
                store.upsert_aoi(aoi).await?;
                println!("Synced AOI: {:22} | {}", aoi.id, aoi.name);
            }
            println!("Total AOIs synced: {}", aois.len());
        }
        Commands::Catalog { action } => {
            let db_url = cli.database_url.context("DATABASE_URL is required")?;
            let store = PgStore::connect(&db_url).await?;

            match action {
                CatalogAction::Sync {
                    aoi,
                    band,
                    products,
                    drop_dir,
                    primary_tracks_only,
                } => {
                    let band_enum = Band::parse_str(&band)?;
                    let prod_list: Vec<Product> = products
                        .split(',')
                        .map(Product::parse_str)
                        .collect::<std::result::Result<Vec<_>, _>>()?;

                    let adapter: Box<dyn SourceAdapter> = if let Some(dir) = drop_dir {
                        Box::new(ManualDropSource::new(dir))
                    } else {
                        let token = EarthdataToken::load(cli.env_file.as_deref())?;
                        let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
                        token.verify_live(&client).await?;
                        Box::new(AsfSource::new(client, token))
                    };

                    let all_aois = AoiConfig::load_all_from_dir(&cli.aois_dir)?;
                    let selected: Vec<AoiConfig> = if aoi == "all" {
                        all_aois
                    } else {
                        all_aois.into_iter().filter(|a| a.id == aoi).collect()
                    };
                    if selected.is_empty() {
                        anyhow::bail!("No AOI config matched '{aoi}'");
                    }

                    for cfg in selected {
                        store.upsert_aoi(&cfg).await?;
                        let q = CatalogQuery {
                            bbox: cfg.bbox,
                            band: band_enum,
                            products: prod_list.clone(),
                            tracks: if primary_tracks_only {
                                cfg.primary_tracks.clone()
                            } else {
                                Vec::new()
                            },
                            direction: None,
                            date_start: parse_opt_date(cfg.date_start.as_deref(), false),
                            date_end: parse_opt_date(cfg.date_end.as_deref(), true),
                        };
                        let records = adapter.search(&q).await?;
                        let n = store.upsert_granules(&records).await?;
                        info!(aoi = %cfg.id, source = adapter.name(), upserted = n, "Catalog sync complete");
                        println!("AOI {:22} | upserted {:4} granules (band={}, source={})", cfg.id, n, band_enum, adapter.name());
                    }
                }
                CatalogAction::Summary { aoi } => {
                    let rows = store.catalog_summary_for_aoi(&aoi).await?;
                    println!("=== Catalog Summary for {aoi} ===");
                    for r in rows {
                        println!(
                            "  {:4} | {:11} | T{:03}-{} | {:4} granules",
                            r.product, r.maturity, r.track, r.direction, r.count
                        );
                    }
                }
            }
        }
        Commands::Event { action: EventAction::Poll } => {
            let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
            let alerts = poll_usgs_pager_alerts(&client).await?;
            println!("USGS PAGER orange/red alerts (past 30 days): {}", alerts.len());
            for ev in alerts {
                println!(
                    "  [{}] {} | M{:.1} | {} | ({:.3}, {:.3})",
                    ev.pager.as_str().to_uppercase(),
                    ev.event_id,
                    ev.magnitude,
                    ev.title,
                    ev.lat,
                    ev.lon
                );
            }
        }
        Commands::DualpolPlates { manifest, start, end, concurrency } => {
            let token = EarthdataToken::load(cli.env_file.as_deref())?;
            let ds = parse_opt_date(Some(&start), false);
            let de = parse_opt_date(Some(&end), true);
            velocity_stack::run_dualpol_plates(&token, &manifest, ds, de, concurrency).await?;
        }
        Commands::GcovPlates { manifest, start, end, concurrency, update_if_newer } => {
            let token = EarthdataToken::load(cli.env_file.as_deref())?;
            let ds = parse_opt_date(Some(&start), false);
            let de = parse_opt_date(Some(&end), true);
            velocity_stack::run_gcov_plates(&token, &manifest, ds, de, concurrency, update_if_newer).await?;
        }
        Commands::StreamScan { start, end, out, manifest, concurrency, update_if_newer } => {
            let token = EarthdataToken::load(cli.env_file.as_deref())?;
            let ds = parse_opt_date(Some(&start), false);
            let de = parse_opt_date(Some(&end), true);
            let report = if let Some(mf) = manifest.as_deref() {
                stream_scan::run_manifest_stream(&token, mf, ds, de, out.as_deref(), concurrency, update_if_newer).await?
            } else {
                stream_scan::run_himalaya_arc_scan(&token, ds, de, out.as_deref()).await?
            };
            println!("=== HIMALAYAN ARC LIVE HTTPS-RANGE SCAN ({}/{} ok in {:.2}s) ===", report.streamed_ok, report.total_sites, report.total_elapsed_secs);
            for s in &report.sites {
                println!("  {:18} | {:8} | valid={:5} | med={:?} | p99={:?} | >=5m={:4} | {:.2}s | {}", s.site_id, s.crid.as_deref().unwrap_or("-"), s.valid_pixels, s.median_m, s.p99_m, s.px_ge_5m, s.stream_secs, s.status);
            }
        }
        Commands::BboxStack {
            site_id, name, bbox, ref_bbox, track, frame, start, end,
            include_provisional, min_coh, min_mean_coh, deramp_mode, max_pair_rms_mm, max_pair_step_mm, concurrency, out_prefix,
        } => {
            let parse_bb = |s: &str| -> Result<[f64; 4]> {
                let ps: Vec<f64> = s.split(',').map(|x| x.trim().parse::<f64>()).collect::<std::result::Result<_, _>>()?;
                if ps.len() != 4 { anyhow::bail!("expected 4 comma-separated floats w,s,e,n"); }
                Ok([ps[0], ps[1], ps[2], ps[3]])
            };
            let bb = parse_bb(&bbox)?;
            let rbb = match ref_bbox { Some(ref s) => Some(parse_bb(s)?), None => None };
            let token = EarthdataToken::load(cli.env_file.as_deref())?;
            let ds = parse_opt_date(Some(&start), false);
            let de = parse_opt_date(Some(&end), true);
            let rep = velocity_stack::run_bbox_velocity_stack(
                &token, &site_id, &name, bb, rbb, track, frame, ds, de,
                include_provisional, min_coh, min_mean_coh, &deramp_mode, max_pair_rms_mm, max_pair_step_mm, concurrency, &out_prefix,
            ).await?;
            println!("{}", serde_json::to_string_pretty(&rep)?);
        }
        Commands::GoffBbox {
            site_id, name, bbox, start, end, include_provisional, high_offset_thresh_m, out_prefix,
        } => {
            let ps: Vec<f64> = bbox.split(',').map(|x| x.trim().parse::<f64>()).collect::<std::result::Result<_, _>>()?;
            if ps.len() != 4 { anyhow::bail!("expected 4 comma-separated floats w,s,e,n"); }
            let bb = [ps[0], ps[1], ps[2], ps[3]];
            let token = EarthdataToken::load(cli.env_file.as_deref())?;
            let ds = parse_opt_date(Some(&start), false);
            let de = parse_opt_date(Some(&end), true);
            let rep = velocity_stack::run_goff_bbox(
                &token, &site_id, &name, bb, ds, de, include_provisional, high_offset_thresh_m, &out_prefix,
            ).await?;
            println!("{}", serde_json::to_string_pretty(&rep)?);
        }
        Commands::VelocityStack { site_id, name, lat, lon, start, end, max_pairs } => {
            let token = EarthdataToken::load(cli.env_file.as_deref())?;
            let ds = parse_opt_date(Some(&start), false);
            let de = parse_opt_date(Some(&end), true);
            let rep = velocity_stack::run_velocity_stack(&token, &site_id, &name, lat, lon, ds, de, max_pairs).await?;
            println!("{}", serde_json::to_string_pretty(&rep)?);
        }
        Commands::GcovDiff { site_id, name, lat, lon, start, end } => {
            let token = EarthdataToken::load(cli.env_file.as_deref())?;
            let ds = parse_opt_date(Some(&start), false);
            let de = parse_opt_date(Some(&end), true);
            let rep = velocity_stack::run_gcov_diff(&token, &site_id, &name, lat, lon, ds, de).await?;
            println!("{}", serde_json::to_string_pretty(&rep)?);
        }
        Commands::Wrapped20m { site_id, name, lat, lon, start, end } => {
            let token = EarthdataToken::load(cli.env_file.as_deref())?;
            let ds = parse_opt_date(Some(&start), false);
            let de = parse_opt_date(Some(&end), true);
            let rep = velocity_stack::run_wrapped_20m(&token, &site_id, &name, lat, lon, ds, de).await?;
            println!("{}", serde_json::to_string_pretty(&rep)?);
        }
        Commands::Run {
            aoi,
            layer,
            band,
            no_iono,
            no_tropo,
            no_tide,
        } => {
            let db_url = cli.database_url.context("DATABASE_URL is required")?;
            let store = PgStore::connect(&db_url).await?;
            let band_enum = Band::parse_str(&band)?;
            let all_aois = AoiConfig::load_all_from_dir(&cli.aois_dir)?;
            let cfg = all_aois
                .into_iter()
                .find(|a| a.id == aoi)
                .with_context(|| format!("AOI '{aoi}' not found in {}", cli.aois_dir.display()))?;
            store.upsert_aoi(&cfg).await?;
            let rows = store.catalog_summary_for_aoi(&cfg.id).await?;
            let total: i64 = rows.iter().map(|r| r.count).sum();
            println!(
                "ONR-CORE RUN PLAN | aoi={} | layer={} | band={} | corr(iono={},tropo={},tide={}) | catalog_granules={}",
                cfg.id, layer, band_enum, !no_iono, !no_tropo, !no_tide, total
            );
            for r in rows {
                println!(
                    "  available: {:4} {:11} T{:03}-{} ({} granules)",
                    r.product, r.maturity, r.track, r.direction, r.count
                );
            }
        }
        Commands::ValidateGnss {
            gnss,
            nisar,
            station,
            corridor,
            incidence_deg,
            heading_deg,
            look,
            max_day_gap,
            max_rms_mm,
            out,
        } => {
            use opennisar_core::validation::{
                parse_gnss_csv, parse_ngl_tenv3, parse_nisar_csv, validate_against_gnss,
                LookDirection,
            };
            let look_dir = LookDirection::parse_str(&look).map_err(anyhow::Error::msg)?;
            let gnss_raw = std::fs::read_to_string(&gnss)
                .with_context(|| format!("read GNSS file {}", gnss.display()))?;
            let is_tenv3 = gnss
                .extension()
                .and_then(|e| e.to_str())
                .map(|e| e.eq_ignore_ascii_case("tenv3"))
                .unwrap_or(false)
                || gnss_raw.lines().any(|l| l.trim_start().starts_with("site "));
            let gnss_obs = if is_tenv3 {
                parse_ngl_tenv3(&gnss_raw).map_err(anyhow::Error::msg)?
            } else {
                parse_gnss_csv(&gnss_raw).map_err(anyhow::Error::msg)?
            };
            let nisar_raw = std::fs::read_to_string(&nisar)
                .with_context(|| format!("read NISAR CSV {}", nisar.display()))?;
            let nisar_obs = parse_nisar_csv(&nisar_raw).map_err(anyhow::Error::msg)?;
            let rep = validate_against_gnss(
                &station,
                &corridor,
                &gnss_obs,
                &nisar_obs,
                incidence_deg,
                heading_deg,
                look_dir,
                max_day_gap,
                max_rms_mm,
            );
            let json = serde_json::to_string_pretty(&rep)?;
            if let Some(out_path) = out {
                std::fs::write(&out_path, format!("{json}
"))
                    .with_context(|| format!("write validation receipt {}", out_path.display()))?;
            }
            println!("{json}");
        }
    }

    Ok(())
}
