use anyhow::{Context, Result};
use chrono::{NaiveDate, Utc};
use clap::{Parser, Subcommand};
use opennisar_core::auth::EarthdataToken;
use opennisar_core::catalog::asf::AsfSource;
use opennisar_core::catalog::{CatalogQuery, SourceAdapter};
use opennisar_core::config::AoiConfig;
use opennisar_core::db::PgStore;
use opennisar_core::provenance::{Band, Product};
use std::path::PathBuf;
use tracing::info;

#[derive(Parser)]
#[command(name = "opennisar", version, about = "OpenNISAR L-band & S-band SAR processing CLI")]
struct Cli {
    /// Optional path to external .env file (outside repo)
    #[arg(long, env = "OPENNISAR_ENV_FILE")]
    env_file: Option<PathBuf>,

    /// PostgreSQL connection string
    #[arg(long, env = "DATABASE_URL")]
    database_url: Option<String>,

    /// Directory containing AOI TOML configs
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
}

#[derive(Subcommand)]
enum AoiAction {
    /// Sync all aois/*.toml files into PostgreSQL/PostGIS
    Sync,
}

#[derive(Subcommand)]
enum CatalogAction {
    /// Search ASF/CMR and idempotently upsert granules into PostGIS
    Sync {
        /// AOI id (e.g. mexico_city, delhi_ncr) or "all"
        #[arg(long)]
        aoi: String,

        /// Radar band (L or S)
        #[arg(long, default_value = "L")]
        band: String,

        /// Comma-separated product list (GUNW,GOFF,GCOV,SME2)
        #[arg(long, default_value = "GUNW,GOFF,GCOV,SME2")]
        products: String,

        /// Restrict to primary tracks defined in AOI config
        #[arg(long, default_value_t = false)]
        primary_tracks_only: bool,
    },

    /// Print stored granule counts per product/maturity/track for an AOI
    Summary {
        #[arg(long)]
        aoi: String,
    },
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
            let db_url = cli
                .database_url
                .context("DATABASE_URL is required for `aoi sync`")?;
            let store = PgStore::connect(&db_url).await?;
            let aois = AoiConfig::load_all_from_dir(&cli.aois_dir)?;
            for aoi in &aois {
                store.upsert_aoi(aoi).await?;
                println!("Synced AOI: {:22} | {}", aoi.id, aoi.name);
            }
            println!("Total AOIs synced: {}", aois.len());
        }
        Commands::Catalog { action } => {
            let db_url = cli
                .database_url
                .context("DATABASE_URL is required for `catalog` commands")?;
            let store = PgStore::connect(&db_url).await?;

            match action {
                CatalogAction::Sync {
                    aoi,
                    band,
                    products,
                    primary_tracks_only,
                } => {
                    let token = EarthdataToken::load(cli.env_file.as_deref())?;
                    let client = reqwest::Client::builder().user_agent("opennisar/0.1").build()?;
                    token.verify_live(&client).await?;
                    let adapter = AsfSource::new(client, token);

                    let band_enum = Band::parse_str(&band)?;
                    let prod_list: Vec<Product> = products
                        .split(',')
                        .map(Product::parse_str)
                        .collect::<std::result::Result<Vec<_>, _>>()?;

                    let all_aois = AoiConfig::load_all_from_dir(&cli.aois_dir)?;
                    let selected: Vec<AoiConfig> = if aoi == "all" {
                        all_aois
                    } else {
                        all_aois.into_iter().filter(|a| a.id == aoi).collect()
                    };
                    if selected.is_empty() {
                        anyhow::bail!("No AOI config matched '{aoi}' in {}", cli.aois_dir.display());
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
                        println!("AOI {:22} | upserted {:4} granules (band={})", cfg.id, n, band_enum);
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
    }

    Ok(())
}
