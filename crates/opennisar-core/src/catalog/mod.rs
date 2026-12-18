pub mod asf;
pub mod drop_folder;

use crate::error::Result;
use crate::provenance::{Band, Direction, GranuleRecord, Product};
use async_trait::async_trait;
use chrono::{DateTime, Utc};

#[derive(Debug, Clone)]
pub struct CatalogQuery {
    pub bbox: [f64; 4],
    pub band: Band,
    pub products: Vec<Product>,
    pub tracks: Vec<i32>,
    pub direction: Option<Direction>,
    pub date_start: Option<DateTime<Utc>>,
    pub date_end: Option<DateTime<Utc>>,
}

#[async_trait]
pub trait SourceAdapter: Send + Sync {
    fn name(&self) -> &'static str;
    async fn search(&self, query: &CatalogQuery) -> Result<Vec<GranuleRecord>>;
}
