"""
Offline-first Place Geocoder (services/anyplace/geocoder.py)
1. Resolves against local SQLite FTS5 index (70,393 GeoNames cities5000 + 528k non-English aliases
   + OpenNISAR geophysical landmarks & curated AOIs) in < 3 ms with $0 cost and no external rate limit.
2. Detects multi-country / multi-region ambiguity (e.g. "San Jose", "Hyderabad", "Springfield") and
   returns structured candidates instead of silently guessing.
3. Optional configurable fallback provider (GEOCODER_PROVIDER=local|nominatim|photon|google) with
   PostGIS caching; never uses public Nominatim for autocomplete.
"""
from __future__ import annotations

import difflib
import json
import math
import os
import pathlib
import sqlite3
import unicodedata
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

PLACES_DB_PATH = pathlib.Path(os.environ.get("OPENNISAR_PLACES_DB", "/data/geocoder/places.sqlite"))
GEOCODER_PROVIDER = os.environ.get("GEOCODER_PROVIDER", "local").strip().lower()
GEOCODER_BASE_URL = os.environ.get("GEOCODER_BASE_URL", "").strip()
GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()


def norm_key(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    out = []
    for ch in s.lower():
        out.append(ch if (ch.isalnum() or ch.isspace()) else " ")
    return " ".join("".join(out).split())


def _dist_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    return math.hypot(
        (lon2 - lon1) * 111.32 * math.cos(math.radians(0.5 * (lat1 + lat2))),
        (lat2 - lat1) * 110.57,
    )


def _row_to_cand(r: tuple) -> Dict[str, Any]:
    return {
        "name": r[1],
        "admin1": r[2] or "",
        "country": r[3] or "",
        "country_code": r[4] or "",
        "lat": round(float(r[5]), 5),
        "lon": round(float(r[6]), 5),
        "population": int(r[7] or 0),
        "default_radius_km": float(r[8] or 10.0),
        "source": r[9],
        "feature_class": r[10] or "",
    }


def _dedup_nearby(cands: List[Dict[str, Any]], km: float = 35.0) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for c in cands:
        if any(_dist_km(c["lat"], c["lon"], e["lat"], e["lon"]) < km for e in out):
            continue
        out.append(c)
    return out


def _matches_qualifier(c: Dict[str, Any], quals: List[str]) -> bool:
    if not quals:
        return True
    hay = " ".join([
        norm_key(c.get("country", "")),
        norm_key(c.get("country_code", "")),
        norm_key(c.get("admin1", "")),
    ])
    aliases = {
        "usa": "united states us",
        "us": "united states us",
        "uk": "united kingdom gb",
        "uae": "united arab emirates ae",
        "ca": "california canada",
        "tx": "texas",
        "ny": "new york",
        "fl": "florida",
        "wa": "washington western australia",
        "az": "arizona",
        "ut": "utah",
        "hi": "hawaii",
        "wy": "wyoming",
        "nv": "nevada",
        "il": "illinois",
        "ma": "massachusetts",
        "mo": "missouri",
        "oh": "ohio",
        "or": "oregon",
    }
    for q in quals:
        qn = norm_key(q)
        if not qn:
            continue
        exp = aliases.get(qn, qn)
        if not any(tok in hay.split() or tok in hay for tok in exp.split()):
            return False
    return True


def _rank_key(c: Dict[str, Any], q_norm: str) -> tuple:
    exact_primary = 1 if norm_key(c["name"]) == q_norm else 0
    is_landmark = 1 if c["source"] == "opennisar_landmark" else 0
    # A megacity alias (e.g. "México" -> Mexico City pop 12M) beats a small exact-name town (pop 130k)
    effective_pop = c["population"] * (3 if exact_primary else 1)
    return (is_landmark, effective_pop, exact_primary)


def resolve_place(
    query: str,
    allow_external_fallback: bool = True,
    db_conn_factory=None,
) -> Dict[str, Any]:
    raw = (query or "").strip()
    if not raw or len(raw) < 2:
        return {"status": "not_found", "query": raw, "error_code": "PLACE_NOT_FOUND", "message": "Place query is empty or too short."}

    parts = [p.strip() for p in raw.split(",") if p.strip()]
    primary_q = parts[0]
    quals = parts[1:]
    qn = norm_key(primary_q)
    full_qn = norm_key(raw)

    if not PLACES_DB_PATH.exists():
        return {"status": "not_found", "query": raw, "error_code": "PLACE_NOT_FOUND", "message": "Local place index not initialized."}

    conn = sqlite3.connect(f"file:{PLACES_DB_PATH}?mode=ro", uri=True)
    try:
        cur = conn.cursor()
        sql_exact = """
            SELECT DISTINCT p.id, p.name, p.admin1, p.country, p.country_code, p.lat, p.lon,
                   p.population, p.default_radius_km, p.source, p.feature_class
            FROM place_aliases a
            JOIN places p ON p.id = a.place_id
            WHERE a.alias_norm = ?
            ORDER BY (p.source = 'opennisar_landmark') DESC, p.population DESC
            LIMIT 40
        """
        rows = cur.execute(sql_exact, (full_qn,)).fetchall()
        match_mode = "exact"
        if not rows and quals:
            rows = cur.execute(sql_exact, (qn,)).fetchall()

        cands = [_row_to_cand(r) for r in rows]
        if quals and cands:
            filtered = [c for c in cands if _matches_qualifier(c, quals)]
            if filtered:
                cands = filtered

        if not cands:
            match_mode = "fts"
            toks = [t for t in qn.split() if len(t) >= 2]
            if toks:
                fts_q = " AND ".join(f'"{t}"*' for t in toks[:4])
                try:
                    rows = cur.execute(
                        """
                        SELECT p.id, p.name, p.admin1, p.country, p.country_code, p.lat, p.lon,
                               p.population, p.default_radius_km, p.source, p.feature_class
                        FROM places_fts f
                        JOIN places p ON p.id = f.rowid
                        WHERE places_fts MATCH ?
                        ORDER BY (p.source = 'opennisar_landmark') DESC, p.population DESC
                        LIMIT 40
                        """,
                        (fts_q,),
                    ).fetchall()
                    cands = [_row_to_cand(r) for r in rows]
                    if quals and cands:
                        filtered = [c for c in cands if _matches_qualifier(c, quals)]
                        if filtered:
                            cands = filtered
                except sqlite3.OperationalError:
                    cands = []

        if not cands and len(qn) >= 4:
            match_mode = "fuzzy"
            pref = qn[:3]
            rows = cur.execute(
                """
                SELECT id, name, admin1, country, country_code, lat, lon,
                       population, default_radius_km, source, feature_class, norm_name
                FROM places
                WHERE norm_name >= ? AND norm_name < ?
                ORDER BY population DESC
                LIMIT 600
                """,
                (pref, pref[:-1] + chr(ord(pref[-1]) + 1)),
            ).fetchall()
            scored = []
            for r in rows:
                ratio = difflib.SequenceMatcher(None, qn, r[11]).ratio()
                if ratio >= 0.80:
                    scored.append((ratio, r[7], _row_to_cand(r[:11])))
            scored.sort(key=lambda x: (-x[0], -x[1]))
            cands = [x[2] for x in scored[:10]]
            if quals and cands:
                filtered = [c for c in cands if _matches_qualifier(c, quals)]
                if filtered:
                    cands = filtered

        if cands:
            cands.sort(key=lambda c: _rank_key(c, qn), reverse=True)
            cands = _dedup_nearby(cands, km=35.0)

            if len(cands) == 1 or cands[0]["source"] == "opennisar_landmark" or quals:
                best = cands[0]
                return {
                    "status": "ok",
                    "query": raw,
                    "match_mode": match_mode,
                    "provider": "local_geonames",
                    "attribution": "GeoNames (CC BY 4.0) + OpenNISAR curated index",
                    "matched": best,
                    "alternatives": cands[1:5],
                }

            top = cands[0]
            second = cands[1]
            same_exact_top2 = (norm_key(top["name"]) == qn and norm_key(second["name"]) == qn)
            distinct_region = (top["country_code"] != second["country_code"]) or (top["admin1"] != second["admin1"])
            pop_close = second["population"] >= max(80_000, 0.20 * max(top["population"], 1))
            if distinct_region and ((same_exact_top2 and second["population"] >= 50_000 and second["population"] >= 0.08 * max(top["population"], 1)) or pop_close):
                top_list = cands[:6]
                summary = "; ".join(
                    f"{c['name']}, {c['admin1'] + ', ' if c['admin1'] else ''}{c['country']} ({c['lat']:.3f}, {c['lon']:.3f})"
                    for c in top_list[:4]
                )
                return {
                    "status": "ambiguous",
                    "query": raw,
                    "error_code": "AMBIGUOUS_PLACE",
                    "message": (
                        f"Multiple places match '{raw}': {summary}. "
                        f"Please specify country/region (e.g. '{top['name']}, {top['country']}') or pass lat/lon."
                    ),
                    "candidates": top_list,
                }

            return {
                "status": "ok",
                "query": raw,
                "match_mode": match_mode,
                "provider": "local_geonames",
                "attribution": "GeoNames (CC BY 4.0) + OpenNISAR curated index",
                "matched": top,
                "alternatives": cands[1:5],
            }
    finally:
        conn.close()

    if allow_external_fallback and GEOCODER_PROVIDER in ("photon", "nominatim", "google"):
        ext = _external_geocode(raw, db_conn_factory=db_conn_factory)
        if ext is not None:
            return ext

    return {
        "status": "not_found",
        "query": raw,
        "error_code": "PLACE_NOT_FOUND",
        "message": (
            f"Place '{raw}' was not found in OpenNISAR's 70,000+ local place index. "
            "Try a nearby city with country (e.g., 'Semarang, Indonesia') or supply lat/lon or bbox."
        ),
    }


def _external_geocode(query: str, db_conn_factory=None) -> Optional[Dict[str, Any]]:
    qn = norm_key(query)
    if db_conn_factory is not None:
        try:
            with db_conn_factory() as conn, conn.cursor() as cur:
                cur.execute(
                    "SELECT payload_json FROM geocode_cache WHERE query_norm = %s AND created_at >= now() - interval '30 days'",
                    (qn,),
                )
                row = cur.fetchone()
                if row and row[0]:
                    return row[0]
        except Exception:
            pass

    res = None
    try:
        if GEOCODER_PROVIDER == "photon" and GEOCODER_BASE_URL:
            u = f"{GEOCODER_BASE_URL.rstrip('/')}/api?{urllib.parse.urlencode({'q': query, 'limit': 5})}"
            req = urllib.request.Request(u, headers={"User-Agent": "OpenNISAR/2.1"})
            with urllib.request.urlopen(req, timeout=5) as r:
                feats = json.loads(r.read().decode()).get("features", [])
            if feats:
                p = feats[0]["properties"]
                lo, la = feats[0]["geometry"]["coordinates"]
                res = {
                    "status": "ok", "query": query, "match_mode": "external_photon",
                    "provider": "photon", "attribution": "OpenStreetMap contributors (ODbL)",
                    "matched": {
                        "name": p.get("name", query), "admin1": p.get("state", ""),
                        "country": p.get("country", ""), "country_code": p.get("countrycode", ""),
                        "lat": round(float(la), 5), "lon": round(float(lo), 5),
                        "population": 0, "default_radius_km": 10.0, "source": "photon", "feature_class": "",
                    },
                    "alternatives": [],
                }
        elif GEOCODER_PROVIDER == "nominatim" and GEOCODER_BASE_URL:
            u = f"{GEOCODER_BASE_URL.rstrip('/')}/search?{urllib.parse.urlencode({'q': query, 'format': 'jsonv2', 'limit': 5, 'addressdetails': 1})}"
            req = urllib.request.Request(u, headers={"User-Agent": "OpenNISAR/2.1"})
            with urllib.request.urlopen(req, timeout=5) as r:
                items = json.loads(r.read().decode())
            if items:
                it = items[0]
                addr = it.get("address") or {}
                res = {
                    "status": "ok", "query": query, "match_mode": "external_nominatim",
                    "provider": "nominatim_selfhosted", "attribution": "OpenStreetMap contributors (ODbL)",
                    "matched": {
                        "name": it.get("name") or query, "admin1": addr.get("state", ""),
                        "country": addr.get("country", ""), "country_code": (addr.get("country_code") or "").upper(),
                        "lat": round(float(it["lat"]), 5), "lon": round(float(it["lon"]), 5),
                        "population": 0, "default_radius_km": 10.0, "source": "nominatim", "feature_class": "",
                    },
                    "alternatives": [],
                }
        elif GEOCODER_PROVIDER == "google" and GOOGLE_MAPS_API_KEY:
            u = "https://maps.googleapis.com/maps/api/geocode/json?" + urllib.parse.urlencode({"address": query, "key": GOOGLE_MAPS_API_KEY})
            with urllib.request.urlopen(u, timeout=5) as r:
                items = json.loads(r.read().decode()).get("results", [])
            if items:
                it = items[0]
                loc = it["geometry"]["location"]
                res = {
                    "status": "ok", "query": query, "match_mode": "external_google",
                    "provider": "google", "attribution": "Google Maps Geocoding API",
                    "matched": {
                        "name": it.get("formatted_address", query), "admin1": "", "country": "", "country_code": "",
                        "lat": round(float(loc["lat"]), 5), "lon": round(float(loc["lng"]), 5),
                        "population": 0, "default_radius_km": 10.0, "source": "google", "feature_class": "",
                    },
                    "alternatives": [],
                }
    except Exception:
        return None

    if res and db_conn_factory is not None:
        try:
            with db_conn_factory() as conn, conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO geocode_cache (query_norm, payload_json) VALUES (%s, %s::jsonb) "
                    "ON CONFLICT (query_norm) DO UPDATE SET payload_json = EXCLUDED.payload_json, created_at = now()",
                    (qn, json.dumps(res)),
                )
                conn.commit()
        except Exception:
            pass
    return res
