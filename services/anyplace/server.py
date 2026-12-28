"""
OpenNISAR Unified Any-Place Service (services/anyplace/server.py)
One Core -> Thin REST (/api/v2 + OpenAPI 3.1), OGC API - Processes (/ogc),
Embeddable Newsroom Map (/embed/{job_id}), and Client-Neutral MCP (/mcp).
"""
from __future__ import annotations

import asyncio
import html
import json
import os
import pathlib
import sys
import time
import urllib.request
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional, Tuple

sys.path.insert(0, "/scratch/pydeps")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import httpx
import psycopg2
import psycopg2.extras
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

import core
import geocoder

# ---------------------------------------------------------------------------
# Runtime Configuration & Cost Caps (Fixed Rule #8)
# ---------------------------------------------------------------------------
DATABASE_URL = os.environ["DATABASE_URL"]
PUBLIC_BASE_URL = (os.environ.get("PUBLIC_BASE_URL") or os.environ.get("ANYPLACE_PUBLIC_BASE") or "https://api.opennisar.org").rstrip("/")
LEGACY_MCP_URL = os.environ.get("LEGACY_MCP_URL", "http://127.0.0.1:8960/mcp")
MAX_CONCURRENT_JOBS = int(os.environ.get("ANYPLACE_MAX_CONCURRENT", "4"))
MAX_QUEUED_JOBS = int(os.environ.get("ANYPLACE_MAX_QUEUED", "50"))
MAX_FRESH_JOBS_PER_DAY = int(os.environ.get("ANYPLACE_MAX_DAILY_JOBS", "250"))
CACHE_TTL_DAYS = int(os.environ.get("ANYPLACE_CACHE_TTL_DAYS", "14"))

# Global worker concurrency gate & in-process tracking
_WORKER_SEM: Optional[asyncio.Semaphore] = None
_ACTIVE_TASKS: Dict[str, asyncio.Task] = {}
_CACHE_LOCK: Optional[asyncio.Lock] = None


def _db_conn():
    return psycopg2.connect(DATABASE_URL)


# ---------------------------------------------------------------------------
# PostGIS Job Queue & Coalescing Cache
# ---------------------------------------------------------------------------
def _db_stats() -> Dict[str, int]:
    with _db_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM anyplace_jobs WHERE status = 'queued'")
        queued = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM anyplace_jobs WHERE status = 'running'")
        running = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*) FROM anyplace_jobs WHERE created_at >= CURRENT_DATE")
        today_fresh = int(cur.fetchone()[0])
        cur.execute("SELECT COALESCE(SUM(coalesced_hits), 0) FROM anyplace_jobs WHERE created_at >= CURRENT_DATE")
        today_coalesced = int(cur.fetchone()[0])
    return {
        "queued": queued,
        "running": running,
        "today_fresh_jobs": today_fresh,
        "today_coalesced_hits": today_coalesced,
        "max_concurrent": MAX_CONCURRENT_JOBS,
        "max_queued": MAX_QUEUED_JOBS,
        "max_daily_fresh_jobs": MAX_FRESH_JOBS_PER_DAY,
    }


def _db_find_cached_or_inflight(cache_key: str) -> Optional[Dict[str, Any]]:
    with _db_conn() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            """
            SELECT job_id, status, progress_pct, progress_msg, trust_label, result_json,
                   error_code, error_message, compute_ms, coalesced_hits, created_at, finished_at
            FROM anyplace_jobs
            WHERE cache_key = %s
              AND (
                status IN ('queued', 'running')
                OR (status IN ('completed', 'refused') AND created_at >= now() - (%s || ' days')::interval)
              )
            ORDER BY CASE status WHEN 'completed' THEN 0 WHEN 'running' THEN 1 WHEN 'queued' THEN 2 ELSE 3 END,
                     created_at DESC
            LIMIT 1
            """,
            (cache_key, str(CACHE_TTL_DAYS)),
        )
        row = cur.fetchone()
        if not row:
            return None
        cur.execute("UPDATE anyplace_jobs SET coalesced_hits = coalesced_hits + 1 WHERE job_id = %s", (row["job_id"],))
        conn.commit()
        return dict(row)


def _db_insert_job(
    job_id: str, cache_key: str, layer: str, bbox: List[float],
    d_start: str, d_end: str, params: Dict[str, Any], webhook_url: Optional[str],
    watch_new_passes: bool = False,
):
    with _db_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO anyplace_jobs (job_id, cache_key, status, layer, bbox_wgs84, date_start, date_end, params_json, progress_pct, progress_msg, webhook_url, watch_new_passes)
            VALUES (%s, %s, 'queued', %s, %s, %s::date, %s::date, %s::jsonb, 0, 'Queued for processing', %s, %s)
            """,
            (job_id, cache_key, layer, bbox, d_start, d_end, json.dumps(params), webhook_url, bool(watch_new_passes and webhook_url)),
        )
        conn.commit()


def _db_update_progress(job_id: str, pct: int, msg: str, status: Optional[str] = None):
    with _db_conn() as conn, conn.cursor() as cur:
        if status == "running":
            cur.execute(
                "UPDATE anyplace_jobs SET status = 'running', started_at = COALESCE(started_at, now()), progress_pct = %s, progress_msg = %s WHERE job_id = %s",
                (pct, msg[:240], job_id),
            )
        else:
            cur.execute(
                "UPDATE anyplace_jobs SET progress_pct = %s, progress_msg = %s WHERE job_id = %s",
                (pct, msg[:240], job_id),
            )
        conn.commit()


def _db_finish_job(job_id: str, result: Dict[str, Any]):
    st = result.get("status", "completed")
    if st not in ("completed", "failed", "refused"):
        st = "completed"
    with _db_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE anyplace_jobs
            SET status = %s, progress_pct = 100, progress_msg = %s,
                trust_label = %s, result_json = %s::jsonb,
                error_code = %s, error_message = %s,
                compute_ms = %s, finished_at = now()
            WHERE job_id = %s
            """,
            (
                st,
                "Finished" if st == "completed" else (result.get("reason") or "Refused")[:240],
                result.get("trust_label"),
                json.dumps(result),
                result.get("error_code"),
                core.scrub_secrets(result.get("reason") or result.get("error") or ""),
                int(result.get("compute_ms") or 0),
                job_id,
            ),
        )
        conn.commit()


def _db_get_job(job_id: str) -> Optional[Dict[str, Any]]:
    with _db_conn() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("SELECT * FROM anyplace_jobs WHERE job_id = %s", (job_id,))
        row = cur.fetchone()
        return dict(row) if row else None


def _db_queue_position_and_eta(job_id: str, status: str) -> Tuple[Optional[int], int]:
    """Compute global FIFO queue position and honest estimated wait time from recent real job durations (B9, Change #8)."""
    avg_secs = 75
    q_pos = None
    try:
        with _db_conn() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT AVG(compute_ms)/1000.0 FROM (SELECT compute_ms FROM anyplace_jobs WHERE status='completed' AND compute_ms > 5000 ORDER BY finished_at DESC LIMIT 12) t"
            )
            r_avg = cur.fetchone()
            if r_avg and r_avg[0]:
                avg_secs = max(30, min(180, int(round(float(r_avg[0])))))
            if status == "queued":
                cur.execute(
                    "SELECT COUNT(*) FROM anyplace_jobs WHERE status = 'queued' AND created_at <= (SELECT created_at FROM anyplace_jobs WHERE job_id = %s)",
                    (job_id,),
                )
                r_pos = cur.fetchone()
                q_pos = max(1, int(r_pos[0])) if r_pos else 1
    except Exception:
        if status == "queued":
            q_pos = 1
    if status == "queued" and q_pos is not None:
        waves = ((q_pos - 1) // max(MAX_CONCURRENT_JOBS, 1)) + 1
        est_wait = waves * avg_secs
    elif status == "running":
        est_wait = max(15, int(avg_secs * 0.6))
    else:
        est_wait = 0
    return q_pos, est_wait


def _db_find_superseding_job(row: Dict[str, Any]) -> Optional[str]:
    """Check if a completed newer v2.1+ run exists for the same layer & nearby bbox (Change #9)."""
    rj = row.get("result_json") or {}
    if isinstance(rj, dict) and str(rj.get("engine_version") or "") >= core.ENGINE_VERSION:
        return None
    bb = row.get("bbox_wgs84")
    if not bb or len(bb) != 4:
        return None
    try:
        with _db_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT job_id FROM anyplace_jobs
                WHERE status = 'completed'
                  AND layer = %s
                  AND job_id != %s
                  AND (result_json->>'engine_version') >= %s
                  AND abs(bbox_wgs84[1] - %s) < 0.03 AND abs(bbox_wgs84[2] - %s) < 0.03
                  AND abs(bbox_wgs84[3] - %s) < 0.03 AND abs(bbox_wgs84[4] - %s) < 0.03
                ORDER BY created_at DESC LIMIT 1
                """,
                (row["layer"], row["job_id"], core.ENGINE_VERSION, bb[0], bb[1], bb[2], bb[3]),
            )
            hit = cur.fetchone()
            return hit[0] if hit else None
    except Exception:
        return None


def _format_job_response(row: Dict[str, Any], cached_or_shared: bool = False) -> Dict[str, Any]:
    base = f"{PUBLIC_BASE_URL}/api/v2/analyses/{row['job_id']}"
    if row["status"] in ("completed", "refused", "failed") and row.get("result_json"):
        out = dict(row["result_json"])
        out["job_id"] = row["job_id"]
        out["status"] = row["status"]
        out["cached_or_shared"] = cached_or_shared
        out["coalesced_hits"] = int(row.get("coalesced_hits") or 0)
        out["permalink"] = f"{PUBLIC_BASE_URL}/a/{row['job_id']}"
        out["api_url"] = base
        out["embed_url"] = f"{PUBLIC_BASE_URL}/embed/{row['job_id']}"
        out["watch_new_passes"] = bool(row.get("watch_new_passes"))
        ev = str(out.get("engine_version") or "2.0.0")
        out.setdefault("engine_version", ev)
        if ev < core.ENGINE_VERSION:
            newer_id = _db_find_superseding_job(row)
            out["superseded_notice"] = {
                "produced_by_engine": ev,
                "current_engine": core.ENGINE_VERSION,
                "superseded_by_job_id": newer_id,
                "superseded_by_permalink": f"{PUBLIC_BASE_URL}/a/{newer_id}" if newer_id else None,
                "message": (
                    f"This preserved record was computed by engine v{ev} and is superseded by v{core.ENGINE_VERSION} job {newer_id}."
                    if newer_id
                    else f"This preserved record was computed by engine v{ev}. Engine v{core.ENGINE_VERSION} is now live with updated unwrapping QA, ESA WorldCover cropland checks, and dual-track consensus; submit a new analysis to compute an updated result."
                ),
            }
        return out
    q_pos, est_wait = _db_queue_position_and_eta(row["job_id"], row["status"])
    return {
        "schema_version": "opennisar.job_status.v2",
        "engine_version": core.ENGINE_VERSION,
        "job_id": row["job_id"],
        "status": row["status"],
        "progress_pct": int(row.get("progress_pct") or 0),
        "progress_msg": row.get("progress_msg") or "",
        "queue_position": q_pos,
        "estimated_wait_secs": est_wait,
        "cached_or_shared": cached_or_shared,
        "coalesced_hits": int(row.get("coalesced_hits") or 0),
        "error_code": row.get("error_code"),
        "error_message": row.get("error_message"),
        "poll_url": base,
        "plain_text": (
            f"Job {row['job_id']} is {row['status']} ({row.get('progress_pct', 0)}%: {row.get('progress_msg', '')})"
            + (f", queue position #{q_pos}" if q_pos is not None else "")
            + (f", estimated wait ~{est_wait}s." if est_wait > 0 else ".")
            + f" Poll {base} or call get_analysis(job_id='{row['job_id']}')."
        ),
    }


async def _fire_webhook(url: str, payload: Dict[str, Any]):
    try:
        if not (url.startswith("https://") or url.startswith("http://127.0.0.1")):
            return
        async with httpx.AsyncClient(timeout=6.0) as client:
            await client.post(url, json=payload, headers={"User-Agent": "OpenNISAR-Webhook/2.0"})
    except Exception:
        pass


async def _run_job_worker(
    job_id: str, layer: str, bbox: List[float],
    d_start: str, d_end: str, include_provisional: bool, include_beta: bool, webhook_url: Optional[str],
):
    assert _WORKER_SEM is not None
    async with _WORKER_SEM:
        _db_update_progress(job_id, 5, "Acquired worker slot; starting analysis", status="running")
        try:
            result = await asyncio.to_thread(
                core.execute_analysis_job,
                job_id, layer, bbox, d_start, d_end,
                include_provisional, include_beta, PUBLIC_BASE_URL,
                lambda pct, msg: _db_update_progress(job_id, pct, msg),
            )
            _db_finish_job(job_id, result)
            if webhook_url:
                await _fire_webhook(webhook_url, result)
        except Exception as ex:
            err_msg = core.scrub_secrets(str(ex))
            fail_payload = {
                "job_id": job_id, "status": "failed", "trust_label": "INCONCLUSIVE",
                "error_code": "INTERNAL_PROCESSING_ERROR", "reason": err_msg,
                "plain_text": f"[INCONCLUSIVE] Analysis failed: {err_msg}",
            }
            _db_finish_job(job_id, fail_payload)
        finally:
            _ACTIVE_TASKS.pop(job_id, None)


# ---------------------------------------------------------------------------
# Unified Core Service Operations (Called identically by REST, OGC, and MCP!)
# ---------------------------------------------------------------------------
class PlaceResolutionError(Exception):
    def __init__(self, status_code: int, code: str, message: str, candidates: Optional[List[Dict[str, Any]]] = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.candidates = candidates or []


def _resolve_place_args(
    place: Optional[str],
    bbox: Optional[List[float]],
    lat: Optional[float],
    lon: Optional[float],
    radius_km: float,
) -> Tuple[Optional[List[float]], Optional[float], Optional[float], float, Optional[Dict[str, Any]]]:
    if bbox is not None or (lat is not None and lon is not None):
        return bbox, lat, lon, radius_km, None
    if place:
        g = geocoder.resolve_place(place, db_conn_factory=_db_conn)
        if g["status"] == "ok":
            m = g["matched"]
            eff_r = radius_km if radius_km != core.DEFAULT_RADIUS_KM else float(m.get("default_radius_km") or core.DEFAULT_RADIUS_KM)
            return None, float(m["lat"]), float(m["lon"]), eff_r, {
                "query": place,
                "name": m["name"],
                "admin1": m.get("admin1", ""),
                "country": m.get("country", ""),
                "country_code": m.get("country_code", ""),
                "lat": m["lat"],
                "lon": m["lon"],
                "provider": g.get("provider", "local_geonames"),
                "attribution": g.get("attribution", "GeoNames (CC BY 4.0)"),
                "match_mode": g.get("match_mode", "exact"),
            }
        if g["status"] == "ambiguous":
            raise PlaceResolutionError(409, "AMBIGUOUS_PLACE", g["message"], g.get("candidates"))
        raise PlaceResolutionError(404, "PLACE_NOT_FOUND", g.get("message", f"Place '{place}' not found."))
    return bbox, lat, lon, radius_km, None


async def svc_submit_analysis(
    bbox: Optional[List[float]] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    radius_km: float = core.DEFAULT_RADIUS_KM,
    layer: str = "displacement",
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    include_provisional: bool = True,
    include_beta: bool = False,
    webhook_url: Optional[str] = None,
    watch_new_passes: bool = False,
    wait_secs: float = 0.0,
    place: Optional[str] = None,
) -> Dict[str, Any]:
    if layer not in ("displacement", "coherence", "backscatter", "offsets", "burnt_field"):
        raise ValueError(f"Unsupported layer '{layer}'. Valid layers: displacement, coherence, backscatter, offsets, burnt_field.")

    bbox, lat, lon, radius_km, resolved_place = _resolve_place_args(place, bbox, lat, lon, radius_km)
    norm_bbox, notes = core.normalize_place(bbox=bbox, lat=lat, lon=lon, radius_km=radius_km)
    d_start, d_end = core.validate_date_window(date_start, date_end)
    eff_beta = bool(include_beta or d_start < "2026-06-17")
    ckey = core.make_cache_key(layer, norm_bbox, d_start, d_end, include_provisional, eff_beta)

    assert _CACHE_LOCK is not None
    async with _CACHE_LOCK:
        # 1. Coalesce against completed cache OR in-flight identical job!
        existing = _db_find_cached_or_inflight(ckey)
        if existing is not None:
            resp = _format_job_response(existing, cached_or_shared=True)
            if notes:
                resp.setdefault("notes", []).extend(notes)
            if resolved_place:
                resp["resolved_place"] = resolved_place
            return resp

        # 2. Enforce queue & daily spend/compute caps (Fixed Rule #8)
        st = _db_stats()
        if st["queued"] >= MAX_QUEUED_JOBS:
            est_retry = max(60, ((st["queued"] // max(MAX_CONCURRENT_JOBS, 1)) + 1) * 70)
            raise RuntimeError(
                f"QUEUE_FULL: System is busy ({st['queued']}/{MAX_QUEUED_JOBS} jobs queued across global fair queue); try again in ~{est_retry} seconds."
            )
        if st["today_fresh_jobs"] >= MAX_FRESH_JOBS_PER_DAY:
            raise RuntimeError(
                f"DAILY_BUDGET_CAP_REACHED: System reached its daily fresh compute cap ({st['today_fresh_jobs']}/{MAX_FRESH_JOBS_PER_DAY} jobs today). Cached results remain available; try again after 00:00 UTC."
            )

        # 3. Create job & launch async worker
        job_id = f"anl_{uuid.uuid4().hex[:12]}"
        _db_insert_job(
            job_id, ckey, layer, norm_bbox, d_start, d_end,
            {"include_provisional": include_provisional, "include_beta": eff_beta, "notes": notes},
            webhook_url, watch_new_passes,
        )
        task = asyncio.create_task(
            _run_job_worker(job_id, layer, norm_bbox, d_start, d_end, include_provisional, eff_beta, webhook_url)
        )
        _ACTIVE_TASKS[job_id] = task

    # Optional bounded wait for quick requests
    if wait_secs > 0:
        deadline = time.monotonic() + min(wait_secs, 30.0)
        while time.monotonic() < deadline:
            row = _db_get_job(job_id)
            if row and row["status"] in ("completed", "failed", "refused"):
                return _format_job_response(row, cached_or_shared=False)
            await asyncio.sleep(0.4)

    row = _db_get_job(job_id)
    assert row is not None
    resp = _format_job_response(row, cached_or_shared=False)
    if notes:
        resp["notes"] = notes
    if resolved_place:
        resp["resolved_place"] = resolved_place
    return resp


def svc_get_analysis(job_id: str) -> Optional[Dict[str, Any]]:
    row = _db_get_job(job_id)
    if not row:
        return None
    return _format_job_response(row, cached_or_shared=False)


# ---------------------------------------------------------------------------
# FastAPI App (Auto-Generated OpenAPI 3.1 Spec!)
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    global _WORKER_SEM, _CACHE_LOCK
    _WORKER_SEM = asyncio.Semaphore(MAX_CONCURRENT_JOBS)
    _CACHE_LOCK = asyncio.Lock()
    core.ARTIFACTS_ROOT.mkdir(parents=True, exist_ok=True)
    # Mark any orphaned running jobs from previous restarts as failed cleanly
    try:
        with _db_conn() as conn, conn.cursor() as cur:
            cur.execute("UPDATE anyplace_jobs SET status = 'failed', error_code = 'WORKER_RESTARTED', error_message = 'Server restarted while job was running; re-submit to run.' WHERE status IN ('queued', 'running')")
            cur.execute("""
                CREATE TABLE IF NOT EXISTS geocode_cache (
                    query_norm TEXT PRIMARY KEY,
                    payload_json JSONB NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
            """)
            conn.commit()
    except Exception:
        pass
    yield


app = FastAPI(
    title="OpenNISAR Any-Place Earth Radar API",
    version="2.2.1",
    description=(
        "Query NASA-ISRO NISAR L-band radar data for any place on Earth. "
        "One canonical core exposed identically over REST (/api/v2), OGC API - Processes (/ogc), "
        "STAC 1.0.0, and the open Model Context Protocol (/mcp). "
        "All results carry explicit trust labels (REVIEWED, AUTOMATIC, INCONCLUSIVE), uncertainty, "
        "reference-area sensitivity tests, and neighbourhood H3-7 scale guarantees."
    ),
    openapi_url="/api/v2/openapi.json",
    docs_url="/api/v2/docs",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ---------------------------------------------------------------------------
# Pydantic Request Schemas (Generate Clean OpenAPI 3.1 Docs Automatically)
# ---------------------------------------------------------------------------
class PlaceCheckRequest(BaseModel):
    place: Optional[str] = Field(None, description="Optional place name (e.g. 'Semarang, Indonesia', 'Quetta', 'Aletsch Glacier'). Resolved offline-first against 70,000+ GeoNames cities + landmarks with multi-country disambiguation.")
    bbox: Optional[List[float]] = Field(None, description="WGS84 bounding box [west, south, east, north], max 2500 km2.")
    lat: Optional[float] = Field(None, description="Latitude in WGS84 degrees (alternative to bbox).")
    lon: Optional[float] = Field(None, description="Longitude in WGS84 degrees (alternative to bbox).")
    radius_km: float = Field(10.0, ge=1.5, le=25.0, description="Half-width in km when using lat/lon (default 10 km -> 20x20 km).")
    date_start: Optional[str] = Field(None, description="Optional ISO start date (YYYY-MM-DD).")
    date_end: Optional[str] = Field(None, description="Optional ISO end date (YYYY-MM-DD).")
    start_date: Optional[str] = Field(None, description="Alias for date_start (ISO YYYY-MM-DD).")
    end_date: Optional[str] = Field(None, description="Alias for date_end (ISO YYYY-MM-DD).")

    def resolved_dates(self):
        return (self.date_start or self.start_date, self.date_end or self.end_date)
    include_provisional: bool = Field(True, description="Include PROVISIONAL (CRID P05023, >= 2026-06-17) alongside VALIDATED (P05036, >= 2026-10-21).")
    include_beta: bool = Field(False, description="Include pre-2026-06-17 BETA commissioning products (not fully calibrated).")


class AnalysisRequest(PlaceCheckRequest):
    layer: Literal["displacement", "coherence", "backscatter", "offsets", "burnt_field"] = Field(
        "displacement", description="Radar layer to compute."
    )
    webhook_url: Optional[str] = Field(None, description="Optional HTTPS webhook URL notified on job completion and (when watch_new_passes=true) on future 12-day pass changes.")
    watch_new_passes: bool = Field(False, description="When true with webhook_url, enroll this location in 12-day new-pass change alerts tied to PostGIS corridor_timeseries.")
    wait_secs: float = Field(0.0, ge=0.0, le=30.0, description="Optional seconds to wait synchronously before returning queued status (0 = return immediately).")


class AlertSubscribeRequest(BaseModel):
    job_id: str = Field(..., description="Completed or queued OpenNISAR Any-Place job_id to monitor on future 12-day NISAR passes.")
    webhook_url: str = Field(..., description="HTTPS webhook URL (or http://127.0.0.1 for local testing) to notify when a new pass lands.")


def _http_err(status_code: int, code: str, message: str, extra: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None):
    body: Dict[str, Any] = {"error": {"code": code, "message": core.scrub_secrets(message)}}
    if extra:
        body["error"].update(extra)
    return JSONResponse(status_code=status_code, content=body, headers=headers or {})


# ---------------------------------------------------------------------------
# REST API v2 Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/v2/health", tags=["System"])
async def api_health():
    return {"status": "ok", "service": "opennisar-anyplace", "version": "2.2.1", "capacity": _db_stats()}


@app.get("/api/v2/layers", tags=["Discovery"])
async def api_list_layers():
    return core.list_layers()


@app.get("/api/v2/places/resolve", tags=["Discovery"])
async def api_resolve_place(q: str = Query(..., min_length=2, description="Place name to resolve (e.g. 'Semarang', 'San Jose, Costa Rica').")):
    res = await asyncio.to_thread(geocoder.resolve_place, q, True, _db_conn)
    if res["status"] == "ambiguous":
        return JSONResponse(status_code=409, content=res)
    if res["status"] == "not_found":
        return JSONResponse(status_code=404, content=res)
    return res


@app.post("/api/v2/places/check", tags=["Discovery"])
async def api_check_place_post(req: PlaceCheckRequest):
    try:
        bb, la, lo, rk, rp = _resolve_place_args(req.place, req.bbox, req.lat, req.lon, req.radius_km)
        out = await asyncio.to_thread(
            core.check_place,
            bb, la, lo, rk,
            req.resolved_dates()[0], req.resolved_dates()[1], req.include_provisional, req.include_beta,
        )
        if rp:
            out["resolved_place"] = rp
        return out
    except PlaceResolutionError as pe:
        return _http_err(pe.status_code, pe.code, pe.message, {"candidates": pe.candidates} if pe.candidates else None)
    except ValueError as ve:
        return _http_err(400, "INVALID_LOCATION_OR_AREA", str(ve))


@app.get("/api/v2/places/check", tags=["Discovery"])
async def api_check_place_get(
    place: Optional[str] = Query(None, description="Place name (e.g. 'Semarang', 'Quetta, Pakistan')."),
    bbox: Optional[str] = Query(None, description="Comma-separated west,south,east,north"),
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    radius_km: float = 10.0,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    include_provisional: bool = True,
):
    try:
        bb = [float(x) for x in bbox.split(",")] if bbox else None
        bb, lat, lon, radius_km, rp = _resolve_place_args(place, bb, lat, lon, radius_km)
        out = await asyncio.to_thread(
            core.check_place, bb, lat, lon, radius_km, date_start, date_end, include_provisional, False
        )
        if rp:
            out["resolved_place"] = rp
        return out
    except PlaceResolutionError as pe:
        return _http_err(pe.status_code, pe.code, pe.message, {"candidates": pe.candidates} if pe.candidates else None)
    except ValueError as ve:
        return _http_err(400, "INVALID_LOCATION_OR_AREA", str(ve))


@app.get("/api/v2/places/nearby", tags=["Discovery"])
async def api_discover_nearby(
    place: Optional[str] = Query(None, description="Optional place name (alternative to lat/lon)."),
    lat: Optional[float] = Query(None, description="Latitude in WGS84 degrees"),
    lon: Optional[float] = Query(None, description="Longitude in WGS84 degrees"),
    radius_km: float = Query(200.0, ge=5.0, le=2000.0),
    mode: Literal["moving", "changed_this_month"] = "moving",
):
    try:
        _, la, lo, _, rp = _resolve_place_args(place, None, lat, lon, 10.0)
        if la is None or lo is None:
            return _http_err(400, "INVALID_LOCATION", "Provide either 'place' or both 'lat' and 'lon'.")
        out = await asyncio.to_thread(core.discover_nearby, la, lo, radius_km, mode, PUBLIC_BASE_URL)
        if rp:
            out["resolved_place"] = rp
        return out
    except PlaceResolutionError as pe:
        return _http_err(pe.status_code, pe.code, pe.message, {"candidates": pe.candidates} if pe.candidates else None)


@app.post("/api/v2/analyses", tags=["Analyses"])
async def api_request_analysis(req: AnalysisRequest):
    try:
        res = await svc_submit_analysis(
            bbox=req.bbox, lat=req.lat, lon=req.lon, radius_km=req.radius_km,
            layer=req.layer, date_start=req.resolved_dates()[0], date_end=req.resolved_dates()[1],
            include_provisional=req.include_provisional, include_beta=req.include_beta,
            webhook_url=req.webhook_url, watch_new_passes=req.watch_new_passes, wait_secs=req.wait_secs,
            place=req.place,
        )
        code = 200 if res.get("status") in ("completed", "refused") else 202
        return JSONResponse(status_code=code, content=res)
    except PlaceResolutionError as pe:
        return _http_err(pe.status_code, pe.code, pe.message, {"candidates": pe.candidates} if pe.candidates else None)
    except ValueError as ve:
        return _http_err(400, "INVALID_REQUEST", str(ve))
    except RuntimeError as re_err:
        msg = str(re_err)
        ec = msg.split(":")[0] if ":" in msg else "RATE_LIMITED"
        return _http_err(429, ec, msg, headers={"Retry-After": "90"})


@app.get("/api/v2/analyses/{job_id}", tags=["Analyses"])
async def api_get_analysis(job_id: str):
    res = svc_get_analysis(job_id)
    if res is None:
        return _http_err(404, "ANALYSIS_NOT_FOUND", f"No analysis job found with id '{job_id}'.")
    return res


@app.get("/api/v2/analyses/{job_id}/map.png", tags=["Artifacts"])
async def api_get_map_png(job_id: str):
    p = core.ARTIFACTS_ROOT / job_id / "map.png"
    if not p.exists():
        return _http_err(404, "ARTIFACT_NOT_READY", "Map image not available for this job.")
    return FileResponse(p, media_type="image/png")


@app.get("/api/v2/analyses/{job_id}/layer.tif", tags=["Artifacts"])
async def api_get_cog(job_id: str):
    p = core.ARTIFACTS_ROOT / job_id / "layer.tif"
    if not p.exists():
        return _http_err(404, "ARTIFACT_NOT_READY", "GeoTIFF COG not available for this job (check if job succeeded or was inconclusive).")
    return FileResponse(p, media_type="image/tiff; application=geotiff; profile=cloud-optimized")


@app.get("/api/v2/analyses/{job_id}/h3_7.geojson", tags=["Artifacts"])
async def api_get_geojson(job_id: str):
    p = core.ARTIFACTS_ROOT / job_id / "h3_7.geojson"
    if not p.exists():
        return _http_err(404, "ARTIFACT_NOT_READY", "H3-7 GeoJSON not available for this job.")
    return FileResponse(p, media_type="application/geo+json")


@app.get("/api/v2/analyses/{job_id}/stac", tags=["Artifacts"])
async def api_get_stac(job_id: str):
    p = core.ARTIFACTS_ROOT / job_id / "stac.json"
    if not p.exists():
        return _http_err(404, "ARTIFACT_NOT_READY", "STAC item not available for this job.")
    return FileResponse(p, media_type="application/geo+json")


@app.post("/api/v2/alerts/subscribe", tags=["Alerts"])
async def api_subscribe_alert(req: AlertSubscribeRequest):
    if not (req.webhook_url.startswith("https://") or req.webhook_url.startswith("http://127.0.0.1")):
        return _http_err(400, "INVALID_WEBHOOK_URL", "webhook_url must use https:// (or http://127.0.0.1 for local testing).")
    row = _db_get_job(req.job_id)
    if not row:
        return _http_err(404, "ANALYSIS_NOT_FOUND", f"No analysis job found with id '{req.job_id}'.")
    with _db_conn() as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE anyplace_jobs SET webhook_url = %s, watch_new_passes = TRUE WHERE job_id = %s",
            (req.webhook_url, req.job_id),
        )
        conn.commit()
    return {
        "status": "subscribed",
        "job_id": req.job_id,
        "watch_new_passes": True,
        "trigger_rule": "Notifies webhook on 6-hour opennisar-refresh check when a newer 12-day NISAR granule lands.",
        "permalink": f"{PUBLIC_BASE_URL}/a/{req.job_id}",
    }


# ---------------------------------------------------------------------------
# Citable Research & Newsroom Permalink (/a/{job_id})
# ---------------------------------------------------------------------------
@app.get("/a/{job_id}", tags=["Embed"])
async def citable_permalink(job_id: str, request: Request):
    res = svc_get_analysis(job_id)
    if res is None:
        if "application/json" in (request.headers.get("accept") or ""):
            return _http_err(404, "ANALYSIS_NOT_FOUND", f"No analysis job found with id '{job_id}'.")
        return HTMLResponse("<h3>OpenNISAR analysis not found.</h3>", status_code=404)
    if "application/json" in (request.headers.get("accept") or "") and "text/html" not in (request.headers.get("accept") or ""):
        return JSONResponse(content=res)

    tl = html.escape(str(res.get("trust_label") or res.get("status") or "PENDING"))
    plain = html.escape(str(res.get("plain_text") or ""))
    win = res.get("window") or {}
    m = res.get("metric") or {}
    prov = res.get("provenance") or {}
    w_str = html.escape(f"{win.get('start', '?')} → {win.get('end', '?')}")
    badge_bg = {"REVIEWED": "#065F46", "AUTOMATIC": "#92400E", "INCONCLUSIVE": "#991B1B"}.get(tl, "#334155")
    perm = f"{PUBLIC_BASE_URL}/a/{job_id}"
    hv = m.get("headline_value")
    hv_str = f"{hv:+.1f} ± {m.get('uncertainty')} {m.get('units','mm/yr')}" if hv is not None else f"No confident headline (±{m.get('uncertainty','?')} mm/yr)"
    bibtex = html.escape(
        f"@misc{{opennisar_{job_id}, title={{OpenNISAR Any-Place Analysis {job_id} ({tl})}}, "
        f"author={{OpenNISAR / NASA-ISRO NISAR L-SAR}}, year={{2026}}, "
        f"note={{Window {win.get('start','?')}/{win.get('end','?')}; Maturity {prov.get('maturity','?')}}}, "
        rf"howpublished={{\url{{{perm}}}}}}}"
    )
    iframe_code = html.escape(f'<iframe src="{PUBLIC_BASE_URL}/embed/{job_id}" width="100%" height="620" style="border:0;border-radius:10px;" loading="lazy"></iframe>')
    sup = res.get("superseded_notice")
    if sup:
        slink = f' <a href="{html.escape(sup["superseded_by_permalink"])}" style="color:#F6C445;font-weight:700">View updated v{html.escape(sup["current_engine"])} record &rarr;</a>' if sup.get("superseded_by_permalink") else ""
        superseded_banner = f'<div style="background:#291802;border-bottom:1px solid #F59E0B;padding:10px 20px;font-size:13px;color:#FDE68A"><strong>Notice (Superseded Engine):</strong> {html.escape(sup["message"])}{slink}</div>'
    else:
        superseded_banner = ""
    return HTMLResponse(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OpenNISAR · {html.escape(job_id)} ({tl})</title>
<style>
body{{margin:0;background:#070B10;color:#E2E8F0;font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;padding:24px 16px}}
.wrap{{max-width:960px;margin:0 auto}}
.card{{background:#111827;border:1px solid #334155;border-radius:12px;overflow:hidden}}
.hdr{{display:flex;justify-content:space-between;align-items:center;padding:16px 20px;border-bottom:1px solid #1E293B;gap:12px;flex-wrap:wrap}}
.badge{{background:{badge_bg};color:#F8FAFC;padding:5px 12px;border-radius:6px;font-weight:700;font-size:12px;letter-spacing:.06em}}
img{{width:100%;display:block;background:#0B0F14}}
.body{{padding:18px 20px;font-size:14px;line-height:1.55}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;margin:14px 0}}
.kv{{background:#0B0F14;border:1px solid #1E293B;border-radius:8px;padding:10px 12px}}
.kv small{{display:block;color:#94A3B8;font-size:11px;text-transform:uppercase;letter-spacing:.05em}}
.kv strong{{display:block;color:#F8FAFC;margin-top:3px;font-size:14px}}
.links{{margin:14px 0;display:flex;flex-wrap:wrap;gap:12px}}
.links a{{color:#F6C445;text-decoration:none;font-size:13px;font-weight:600}}
pre{{background:#0B0F14;border:1px solid #1E293B;border-radius:8px;padding:10px 12px;font-size:12px;color:#94A3B8;overflow-x:auto;white-space:pre-wrap;word-break:break-all}}
</style></head><body><div class="wrap"><div class="card">
  <div class="hdr"><div><strong>OpenNISAR Permanent Record · {html.escape(job_id)}</strong><div style="color:#94A3B8;font-size:12px;margin-top:2px">Window {w_str} · Primary {html.escape(str(res.get('primary_track') or 'n/a'))} · Engine v{html.escape(str(res.get('engine_version') or '2.0.0'))}</div></div><span class="badge">TRUST: {tl}</span></div>
  {superseded_banner}
  <img src="/api/v2/analyses/{html.escape(job_id)}/map.png" alt="OpenNISAR Trust-Stamped Map ({tl})">
  <div class="body">
    <p>{plain}</p>
    <div class="grid">
      <div class="kv"><small>Headline Metric</small><strong>{html.escape(hv_str)}</strong></div>
      <div class="kv"><small>Area Typical Median</small><strong>{html.escape(str(m.get('typical_median_mm_yr', 'n/a')))} mm/yr</strong></div>
      <div class="kv"><small>Finding Status</small><strong>{html.escape(str(res.get('finding_status') or res.get('status')))}</strong></div>
      <div class="kv"><small>Maturity / Pairs</small><strong>{html.escape(str(prov.get('maturity','n/a')))} ({html.escape(str(prov.get('n_pairs','0')))} pairs)</strong></div>
    </div>
    <div class="links">
      <a href="/api/v2/analyses/{html.escape(job_id)}">Canonical JSON</a>
      <a href="/api/v2/analyses/{html.escape(job_id)}/layer.tif">Cloud-Optimized GeoTIFF</a>
      <a href="/api/v2/analyses/{html.escape(job_id)}/h3_7.geojson">H3-7 GeoJSON</a>
      <a href="/api/v2/analyses/{html.escape(job_id)}/stac">STAC 1.0.0</a>
      <a href="/embed/{html.escape(job_id)}">Newsroom Embed View</a>
    </div>
    <small style="color:#94A3B8;text-transform:uppercase;letter-spacing:.05em">BibTeX Citation</small>
    <pre>{bibtex}</pre>
    <small style="color:#94A3B8;text-transform:uppercase;letter-spacing:.05em">Newsroom Iframe Embed</small>
    <pre>{iframe_code}</pre>
  </div>
</div></div></body></html>""")


# ---------------------------------------------------------------------------
# Embeddable Newsroom Map & Citable Permalink (/embed/{job_id})
# ---------------------------------------------------------------------------
@app.get("/embed/{job_id}", response_class=HTMLResponse, tags=["Embed"])
async def embed_map(job_id: str):
    res = svc_get_analysis(job_id)
    if res is None:
        return HTMLResponse("<h3>OpenNISAR analysis not found.</h3>", status_code=404)
    tl = html.escape(str(res.get("trust_label") or res.get("status") or "PENDING"))
    plain = html.escape(str(res.get("plain_text") or ""))
    win = res.get("window") or {}
    w_str = html.escape(f"{win.get('start', '?')} → {win.get('end', '?')}")
    badge_bg = {"REVIEWED": "#065F46", "AUTOMATIC": "#92400E", "INCONCLUSIVE": "#991B1B"}.get(tl, "#334155")
    cite = html.escape(f"OpenNISAR Any-Place Analysis ({job_id}), Trust: {tl}, Window: {win.get('start','?')}/{win.get('end','?')}, URL: {PUBLIC_BASE_URL}/api/v2/analyses/{job_id}")
    sup_e = res.get("superseded_notice")
    if sup_e:
        sl = f' <a href="{html.escape(sup_e["superseded_by_permalink"])}" target="_top" style="color:#F6C445">View updated record &rarr;</a>' if sup_e.get("superseded_by_permalink") else ""
        sup_emb_banner = f'<div style="background:#291802;border-bottom:1px solid #F59E0B;padding:8px 16px;font-size:12px;color:#FDE68A"><strong>Superseded Engine v{html.escape(sup_e["produced_by_engine"])}:</strong> {html.escape(sup_e["message"])}{sl}</div>'
    else:
        sup_emb_banner = ""
    return HTMLResponse(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OpenNISAR · {html.escape(job_id)} ({tl})</title>
<style>
body{{margin:0;background:#0B0F14;color:#E2E8F0;font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;padding:16px}}
.card{{max-width:920px;margin:0 auto;background:#111827;border:1px solid #334155;border-radius:10px;overflow:hidden}}
.hdr{{display:flex;justify-content:space-between;align-items:center;padding:12px 16px;border-bottom:1px solid #1E293B}}
.badge{{background:{badge_bg};color:#F8FAFC;padding:4px 10px;border-radius:6px;font-weight:700;font-size:12px;letter-spacing:.05em}}
img{{width:100%;display:block;background:#0B0F14}}
.body{{padding:14px 16px;font-size:14px;line-height:1.5}}
.links a{{color:#F6C445;margin-right:14px;text-decoration:none;font-size:13px}}
.cite{{margin-top:10px;padding:8px 10px;background:#0B0F14;border:1px solid #1E293B;border-radius:6px;font-family:monospace;font-size:12px;color:#94A3B8;word-break:break-all}}
</style></head><body>
<div class="card">
  <div class="hdr"><strong>OpenNISAR · {html.escape(job_id)} · {w_str}</strong><span class="badge">TRUST: {tl}</span></div>
  {sup_emb_banner}
  <img src="/api/v2/analyses/{html.escape(job_id)}/map.png" alt="OpenNISAR radar map ({tl})">
  <div class="body">
    <p>{plain}</p>
    <div class="links">
      <a href="/api/v2/analyses/{html.escape(job_id)}">JSON Result</a>
      <a href="/api/v2/analyses/{html.escape(job_id)}/stac">STAC 1.0.0</a>
      <a href="/api/v2/analyses/{html.escape(job_id)}/h3_7.geojson">H3-7 GeoJSON</a>
      <a href="/api/v2/analyses/{html.escape(job_id)}/layer.tif">GeoTIFF COG</a>
    </div>
    <div class="cite">Cite: {cite}</div>
  </div>
</div></body></html>""")


# ---------------------------------------------------------------------------
# OGC API - Processes Conformance Endpoints (/ogc/*)
# ---------------------------------------------------------------------------
@app.get("/ogc", tags=["OGC API - Processes"])
async def ogc_landing():
    return {
        "title": "OpenNISAR OGC API - Processes",
        "description": "Standards-compliant geospatial process interface over OpenNISAR Any-Place Core.",
        "links": [
            {"rel": "self", "type": "application/json", "href": f"{PUBLIC_BASE_URL}/ogc"},
            {"rel": "conformance", "type": "application/json", "href": f"{PUBLIC_BASE_URL}/ogc/conformance"},
            {"rel": "http://www.opengis.net/def/rel/ogc/1.0/processes", "type": "application/json", "href": f"{PUBLIC_BASE_URL}/ogc/processes"},
            {"rel": "service-desc", "type": "application/vnd.oai.openapi+json;version=3.1", "href": f"{PUBLIC_BASE_URL}/api/v2/openapi.json"},
        ],
    }


@app.get("/ogc/conformance", tags=["OGC API - Processes"])
async def ogc_conformance():
    return {
        "conformsTo": [
            "http://www.opengis.net/spec/ogcapi-processes-1/1.0/conf/core",
            "http://www.opengis.net/spec/ogcapi-processes-1/1.0/conf/json",
            "http://www.opengis.net/spec/ogcapi-processes-1/1.0/conf/job-list",
        ]
    }


@app.get("/ogc/processes", tags=["OGC API - Processes"])
async def ogc_processes():
    return {
        "processes": [
            {
                "id": "opennisar-anyplace-analysis",
                "title": "OpenNISAR Any-Place Radar Analysis",
                "version": "2.2.1",
                "jobControlOptions": ["async-execute", "sync-execute"],
                "outputTransmission": ["value", "reference"],
                "description": "Compute calibrated NISAR L-band displacement, coherence, backscatter, or cryosphere offsets for any place on Earth (max 2500 km2, H3-7 neighbourhood scale).",
                "links": [{"rel": "http://www.opengis.net/def/rel/ogc/1.0/execute", "href": f"{PUBLIC_BASE_URL}/ogc/processes/opennisar-anyplace-analysis/execution"}],
            }
        ]
    }


@app.get("/ogc/processes/opennisar-anyplace-analysis", tags=["OGC API - Processes"])
async def ogc_process_description():
    return {
        "id": "opennisar-anyplace-analysis",
        "title": "OpenNISAR Any-Place Radar Analysis",
        "version": "2.2.1",
        "jobControlOptions": ["async-execute", "sync-execute"],
        "outputTransmission": ["value", "reference"],
        "description": "Compute calibrated NASA-ISRO NISAR L-band displacement, coherence, backscatter, or cryosphere offsets for any place on Earth (max 2500 km2, H3-7 neighbourhood scale).",
        "inputs": {
            "bbox": {"title": "Bounding Box (WGS84 [W,S,E,N])", "schema": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4}},
            "lat": {"title": "Latitude (WGS84)", "schema": {"type": "number"}},
            "lon": {"title": "Longitude (WGS84)", "schema": {"type": "number"}},
            "radius_km": {"title": "Half-width (km)", "schema": {"type": "number", "default": 10.0, "minimum": 1.5, "maximum": 25.0}},
            "layer": {"title": "Radar Layer", "schema": {"type": "string", "enum": ["displacement", "coherence", "backscatter", "offsets", "burnt_field"], "default": "displacement"}},
            "date_start": {"title": "ISO Start Date", "schema": {"type": "string", "format": "date"}},
            "date_end": {"title": "ISO End Date", "schema": {"type": "string", "format": "date"}},
        },
        "outputs": {
            "result": {"title": "Canonical OpenNISAR Analysis JSON + Artifacts (COG, PNG, H3-7 GeoJSON, STAC)", "schema": {"type": "object"}},
        },
        "links": [
            {"rel": "self", "type": "application/json", "href": f"{PUBLIC_BASE_URL}/ogc/processes/opennisar-anyplace-analysis"},
            {"rel": "http://www.opengis.net/def/rel/ogc/1.0/execute", "type": "application/json", "href": f"{PUBLIC_BASE_URL}/ogc/processes/opennisar-anyplace-analysis/execution"},
        ],
    }


@app.get("/ogc/jobs", tags=["OGC API - Processes"])
async def ogc_list_jobs(limit: int = Query(20, ge=1, le=100)):
    with _db_conn() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            "SELECT job_id, status, progress_pct, progress_msg, created_at, finished_at FROM anyplace_jobs ORDER BY created_at DESC LIMIT %s",
            (limit,),
        )
        rows = cur.fetchall()
    jobs = []
    for r in rows:
        ogc_st = {"queued": "accepted", "running": "running", "completed": "successful", "refused": "dismissed", "failed": "failed"}.get(r["status"], "running")
        jobs.append({
            "processID": "opennisar-anyplace-analysis",
            "type": "process",
            "jobID": r["job_id"],
            "status": ogc_st,
            "progress": int(r.get("progress_pct") or 0),
            "message": r.get("progress_msg") or "",
            "links": [{"rel": "monitor", "href": f"{PUBLIC_BASE_URL}/ogc/jobs/{r['job_id']}"}],
        })
    return {"jobs": jobs, "links": [{"rel": "self", "href": f"{PUBLIC_BASE_URL}/ogc/jobs"}]}


@app.post("/ogc/processes/opennisar-anyplace-analysis/execution", tags=["OGC API - Processes"])
async def ogc_execute(request: Request):
    body = await request.json()
    inp = body.get("inputs", body)
    try:
        res = await svc_submit_analysis(
            bbox=inp.get("bbox"), lat=inp.get("lat"), lon=inp.get("lon"),
            radius_km=float(inp.get("radius_km", 10.0)),
            layer=str(inp.get("layer", "displacement")),
            date_start=inp.get("date_start") or inp.get("start_date"), date_end=inp.get("date_end") or inp.get("end_date"),
            include_provisional=bool(inp.get("include_provisional", True)),
            include_beta=bool(inp.get("include_beta", False)),
            webhook_url=inp.get("webhook_url"), watch_new_passes=bool(inp.get("watch_new_passes", False)),
            wait_secs=float(inp.get("wait_secs", 0.0)),
        )
        ogc_status = {"queued": "accepted", "running": "running", "completed": "successful", "refused": "dismissed", "failed": "failed"}.get(res["status"], "accepted")
        return JSONResponse(
            status_code=200 if ogc_status == "successful" else 201,
            content={
                "processID": "opennisar-anyplace-analysis",
                "type": "process",
                "jobID": res["job_id"],
                "status": ogc_status,
                "progress": res.get("progress_pct", 100 if ogc_status == "successful" else 0),
                "message": res.get("plain_text") or res.get("progress_msg", ""),
                "links": [
                    {"rel": "monitor", "href": f"{PUBLIC_BASE_URL}/ogc/jobs/{res['job_id']}"},
                    {"rel": "http://www.opengis.net/def/rel/ogc/1.0/results", "href": f"{PUBLIC_BASE_URL}/ogc/jobs/{res['job_id']}/results"},
                ],
            },
        )
    except ValueError as ve:
        return _http_err(400, "INVALID_OGC_INPUT", str(ve))
    except RuntimeError as re_err:
        return _http_err(429, "CAPACITY_LIMIT", str(re_err))


@app.get("/ogc/jobs/{job_id}", tags=["OGC API - Processes"])
async def ogc_job_status(job_id: str):
    res = svc_get_analysis(job_id)
    if res is None:
        return _http_err(404, "NO_SUCH_JOB", f"Job {job_id} not found.")
    ogc_status = {"queued": "accepted", "running": "running", "completed": "successful", "refused": "dismissed", "failed": "failed"}.get(res["status"], "running")
    return {
        "processID": "opennisar-anyplace-analysis",
        "jobID": job_id,
        "status": ogc_status,
        "progress": res.get("progress_pct", 100 if ogc_status in ("successful", "dismissed") else 0),
        "message": res.get("plain_text") or res.get("progress_msg", ""),
        "links": [{"rel": "http://www.opengis.net/def/rel/ogc/1.0/results", "href": f"{PUBLIC_BASE_URL}/ogc/jobs/{job_id}/results"}],
    }


@app.get("/ogc/jobs/{job_id}/results", tags=["OGC API - Processes"])
async def ogc_job_results(job_id: str):
    res = svc_get_analysis(job_id)
    if res is None:
        return _http_err(404, "NO_SUCH_JOB", f"Job {job_id} not found.")
    return res


# ---------------------------------------------------------------------------
# Open Client-Neutral MCP Server (POST /mcp + /.well-known/mcp.json)
# Preserves all 6 legacy tools unchanged + adds 5 Any-Place open tools!
# ---------------------------------------------------------------------------
LEGACY_TOOL_NAMES = {
    "list_aois", "get_catalog_summary", "get_zonal_stats",
    "get_granule_provenance", "get_rapid_events", "get_evidence_card",
}

ANYPLACE_MCP_TOOLS = [
    {
        "name": "list_layers",
        "description": (
            "List every radar analysis layer supported for arbitrary locations on Earth "
            "(displacement, coherence, backscatter, offsets, burnt_field), including units, "
            "geographic coverage limits, minimum pair requirements, maturity windows, and known failure modes. "
            "Call this first when unsure which radar product fits a user's question."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"title": "List Supported Radar Layers", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "check_place",
        "description": (
            "Check what NASA-ISRO NISAR satellite data exists for any place on Earth (given bbox [west,south,east,north] "
            "or lat/lon + radius_km) and which layers can be measured there, with zero radar processing (~1 second). "
            "Also reports whether any human-reviewed corridor already covers the area. Always call this before request_analysis."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "place": {"type": "string", "description": "Place name (e.g. 'Semarang, Indonesia', 'Quetta', 'Aletsch Glacier'). Alternative to lat/lon or bbox; returns candidates if ambiguous."},
                "bbox": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4, "description": "WGS84 bounding box [west, south, east, north] (max 2500 km2)."},
                "lat": {"type": "number", "description": "Latitude in WGS84 degrees (alternative to bbox)."},
                "lon": {"type": "number", "description": "Longitude in WGS84 degrees (alternative to bbox)."},
                "radius_km": {"type": "number", "default": 10.0, "description": "Half-width in km when using lat/lon (1.5 to 25 km)."},
                "date_start": {"type": "string", "description": "Optional start date YYYY-MM-DD."},
                "date_end": {"type": "string", "description": "Optional end date YYYY-MM-DD."},
                "include_provisional": {"type": "boolean", "default": True, "description": "Include PROVISIONAL (>=2026-06-17) alongside VALIDATED (>=2026-10-21)."},
            },
        },
        "annotations": {"title": "Check NISAR Coverage for Any Place", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
    },
    {
        "name": "request_analysis",
        "description": (
            "Run or retrieve a calibrated NISAR radar analysis for any place on Earth (max 2500 km2, neighbourhood H3-7 scale). "
            "Returns a cached/saved result immediately if available, shares an in-flight duplicate job, or starts a new background job "
            "returning a job_id to poll with get_analysis. Enforces automatic quality gates (returns INCONCLUSIVE instead of forced numbers)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "place": {"type": "string", "description": "Place name (e.g. 'Semarang, Indonesia', 'Quetta', 'Aletsch Glacier'). Alternative to lat/lon or bbox; returns candidates if ambiguous."},
                "bbox": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4, "description": "WGS84 bounding box [west, south, east, north] (max 2500 km2)."},
                "lat": {"type": "number", "description": "Latitude in WGS84 degrees (alternative to bbox)."},
                "lon": {"type": "number", "description": "Longitude in WGS84 degrees (alternative to bbox)."},
                "radius_km": {"type": "number", "default": 10.0, "description": "Half-width in km when using lat/lon."},
                "layer": {"type": "string", "enum": ["displacement", "coherence", "backscatter", "offsets", "burnt_field"], "default": "displacement"},
                "date_start": {"type": "string", "description": "Optional start date YYYY-MM-DD (default 2026-06-17)."},
                "date_end": {"type": "string", "description": "Optional end date YYYY-MM-DD (default today)."},
                "include_provisional": {"type": "boolean", "default": True},
                "wait_secs": {"type": "number", "default": 0, "description": "Optional seconds to wait synchronously (0-30s)."},
            },
        },
        "annotations": {"title": "Request Any-Place Radar Analysis", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
    },
    {
        "name": "get_analysis",
        "description": (
            "Fetch progress, the full structured + plain-text radar result (trust label, value, uncertainty, typical vs extreme, "
            "separate tracks, 4-way reference-area checks, COG/STAC/GeoJSON/PNG map URLs), or the plain-language refusal reason for an analysis job_id."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"job_id": {"type": "string", "description": "Analysis job identifier returned by request_analysis."}},
            "required": ["job_id"],
        },
        "annotations": {"title": "Get Analysis Status or Result", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "discover_nearby",
        "description": (
            "Answer 'What is moving near me?' or 'What changed this month?' by searching monitored corridors near given coordinates "
            "and suggesting on-demand analysis if no pre-monitored corridor covers the exact spot."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "place": {"type": "string", "description": "Optional place name (alternative to lat/lon)."},
                "lat": {"type": "number", "description": "Latitude in WGS84 degrees."},
                "lon": {"type": "number", "description": "Longitude in WGS84 degrees."},
                "radius_km": {"type": "number", "default": 200.0},
                "mode": {"type": "string", "enum": ["moving", "changed_this_month"], "default": "moving"},
            },
            "required": [],
        },
        "annotations": {"title": "Discover Nearby Ground Motion or Changes", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
]


async def _proxy_legacy_mcp(payload: Dict[str, Any]) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        r = await client.post(LEGACY_MCP_URL, json=payload, headers={"Content-Type": "application/json"})
        return r.json()


@app.get("/.well-known/mcp.json", tags=["MCP"])
async def well_known_mcp():
    return {
        "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
        "name": "org.opennisar/radar",
        "title": "OpenNISAR Radar Intelligence (Any Place on Earth)",
        "description": "Open client-neutral MCP server for NASA-ISRO NISAR ground displacement, coherence, backscatter, and cryosphere offsets for any place on Earth.",
        "version": "2.2.1",
        "remotes": [{"type": "streamable-http", "url": f"{PUBLIC_BASE_URL}/mcp"}],
    }


@app.api_route("/mcp", methods=["GET", "HEAD"], tags=["MCP"])
async def mcp_info_endpoint(request: Request):
    accept = (request.headers.get("accept") or "").lower()
    if request.method == "GET" and "text/event-stream" in accept and "application/json" not in accept:
        return JSONResponse(
            {"detail": "SSE stream not offered on GET /mcp; use POST /mcp (Streamable HTTP)"},
            status_code=405,
            headers={"Allow": "POST, HEAD"},
        )
    return {
        "status": "ok",
        "name": "org.opennisar/radar",
        "title": "OpenNISAR Radar Intelligence (Any Place on Earth)",
        "version": "2.2.1",
        "transport": "streamable-http",
        "endpoint": f"{PUBLIC_BASE_URL}/mcp",
        "serverCard": f"{PUBLIC_BASE_URL}/mcp/server-card",
        "auth": "none",
    }


@app.post("/mcp", tags=["MCP"])
async def mcp_endpoint(request: Request):
    body = await request.json()
    req_id = body.get("id", 1)
    method = body.get("method", "")
    params = body.get("params") or {}

    if method == "initialize":
        proto = params.get("protocolVersion") or "2025-03-26"
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "serverInfo": {"name": "opennisar-mcp", "version": "2.2.1"},
                "capabilities": {"tools": {"listChanged": True}},
            },
        }

    if method == "notifications/initialized":
        return JSONResponse(status_code=202, content={})

    if method == "tools/list":
        # Merge existing 6 tools verbatim from live legacy MCP + 5 new open Any-Place tools!
        legacy_tools = []
        try:
            lr = await _proxy_legacy_mcp({"jsonrpc": "2.0", "id": req_id, "method": "tools/list", "params": {}})
            legacy_tools = lr.get("result", {}).get("tools", [])
        except Exception:
            pass
        for _lt in legacy_tools:
            if isinstance(_lt, dict) and isinstance(_lt.get("description"), str):
                _lt["description"] = _lt["description"].replace("101 monitored", "103 monitored")
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": legacy_tools + ANYPLACE_MCP_TOOLS},
        }

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}

        # Preserve all 6 existing MCP tools unchanged; add helpful any-place pointer ONLY on unknown AOI error (A13)
        if name in LEGACY_TOOL_NAMES:
            res_leg = await _proxy_legacy_mcp(body)
            if name == "get_evidence_card" and isinstance(res_leg, dict):
                r_obj = res_leg.get("result") or {}
                txt_all = " ".join(str(c.get("text", "")) for c in (r_obj.get("content") or []) if isinstance(c, dict))
                if r_obj.get("isError") or "not found" in txt_all.lower() or "unknown aoi" in txt_all.lower():
                    q_aoi = str(args.get("aoi_id") or args.get("aoi") or "")
                    hint = (
                        f" Tip: '{q_aoi}' is not a pre-indexed curated AOI, but OpenNISAR can analyze ANY land on Earth on demand. "
                        f"Call check_place(place='{q_aoi}') or request_analysis(place='{q_aoi}') to check coverage and compute a live result."
                    )
                    if isinstance(r_obj.get("content"), list):
                        r_obj["content"].append({"type": "text", "text": hint})
            return res_leg

        try:
            if name == "list_layers":
                data = core.list_layers()
            elif name == "check_place":
                bb, la, lo, rk, rp = _resolve_place_args(
                    args.get("place"), args.get("bbox"), args.get("lat"), args.get("lon"), float(args.get("radius_km", 10.0))
                )
                data = await asyncio.to_thread(
                    core.check_place,
                    bb, la, lo, rk,
                    args.get("date_start") or args.get("start_date"), args.get("date_end") or args.get("end_date"),
                    bool(args.get("include_provisional", True)),
                    bool(args.get("include_beta", False)),
                )
                if rp:
                    data["resolved_place"] = rp
            elif name == "request_analysis":
                data = await svc_submit_analysis(
                    bbox=args.get("bbox"), lat=args.get("lat"), lon=args.get("lon"),
                    radius_km=float(args.get("radius_km", 10.0)),
                    layer=str(args.get("layer", "displacement")),
                    date_start=args.get("date_start") or args.get("start_date"), date_end=args.get("date_end") or args.get("end_date"),
                    include_provisional=bool(args.get("include_provisional", True)),
                    include_beta=bool(args.get("include_beta", False)),
                    wait_secs=float(args.get("wait_secs", 0.0)),
                    place=args.get("place"),
                )
            elif name == "get_analysis":
                jid = str(args.get("job_id") or "")
                data = svc_get_analysis(jid)
                if data is None:
                    data = {"error": {"code": "ANALYSIS_NOT_FOUND", "message": f"No analysis job found with id '{jid}'."}}
            elif name == "discover_nearby":
                _, la, lo, _, rp = _resolve_place_args(
                    args.get("place"), None, args.get("lat"), args.get("lon"), 10.0
                )
                if la is None or lo is None:
                    raise ValueError("Provide either 'place' or both 'lat' and 'lon'.")
                data = await asyncio.to_thread(
                    core.discover_nearby,
                    la, lo,
                    float(args.get("radius_km", 200.0)),
                    str(args.get("mode", "moving")),
                    PUBLIC_BASE_URL,
                )
                if rp:
                    data["resolved_place"] = rp
            else:
                return {
                    "jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool '{name}'. Call tools/list to see available tools."},
                }

            # Return BOTH structured JSON text AND structuredContent so any MCP client (with or without image support) gets the full answer!
            content_blocks = []
            if isinstance(data, dict) and data.get("plain_text"):
                content_blocks.append({"type": "text", "text": str(data["plain_text"])})
            content_blocks.append({"type": "text", "text": json.dumps(data, indent=2)})
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": content_blocks,
                    "structuredContent": data,
                    "isError": "error" in data and isinstance(data["error"], dict),
                },
            }
        except PlaceResolutionError as pe:
            err_obj = {"error": {"code": pe.code, "message": pe.message, **({"candidates": pe.candidates} if pe.candidates else {})}}
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(err_obj, indent=2)}],
                    "structuredContent": err_obj,
                    "isError": True,
                },
            }
        except (ValueError, RuntimeError, KeyError) as ex:
            err_obj = {"error": {"code": "TOOL_ERROR", "message": core.scrub_secrets(str(ex))}}
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(err_obj, indent=2)}],
                    "structuredContent": err_obj,
                    "isError": True,
                },
            }

    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unsupported MCP method '{method}'."}}
