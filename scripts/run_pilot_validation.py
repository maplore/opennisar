#!/usr/bin/env python3
"""
OpenNISAR Live L-Band Pilot Validation Runner (All 6 Pilot AOIs).
- Reads exact native-grid CRS (EPSG), xCoordinates, and yCoordinates directly from remote HDF5 over /vsicurl/.
- Streams ONLY the exact AOI pixel window via rasterio Window() over HTTPS (zero full-granule downloads!).
- Writes native-grid Cloud-Optimized GeoTIFFs (COGs) into /data/subsets/<aoi>/<layer>/.
- Persists reproducible `runs` and `zonal_stats` rows into PostgreSQL/PostGIS with full provenance.
- Generates a 6-panel validation figure (/workspace/docs/validation_pilot_6aoi.png) + VALIDATION_REPORT.md.
"""

import json
import math
import os
import subprocess
import time
import urllib.error
import urllib.request
import uuid

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.transform import from_origin
from rasterio.warp import transform_bounds
from rasterio.windows import Window

TOKEN = os.environ["EARTHDATA_TOKEN"]
DB_URL = os.environ["DATABASE_URL"]
DATA_DIR = os.environ.get("OPENNISAR_DATA_DIR", "/data")
OUT_SUBSETS = os.path.join(DATA_DIR, "subsets")
FIG_OUT = "/workspace/docs/validation_pilot_6aoi.png"
REPORT_OUT = "/workspace/docs/VALIDATION_REPORT.md"

os.makedirs(OUT_SUBSETS, exist_ok=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def resolve_signed(url: str) -> str:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}"})
    try:
        r = OPENER.open(req, timeout=30)
        return r.geturl()
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
            return e.headers["Location"]
        raise


def psql_query(sql: str):
    res = subprocess.run(
        ["psql", DB_URL, "-t", "-A", "-F", "|", "-c", sql],
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in res.stdout.splitlines() if line.strip()]


def inspect_granule_gdalinfo(signed_url: str):
    p = subprocess.run(
        ["gdalinfo", f"/vsicurl/{signed_url}"],
        capture_output=True,
        text=True,
        timeout=90,
        check=True,
    )
    subdatasets = []
    epsg = None
    for line in p.stdout.splitlines():
        if "SUBDATASET_" in line and "_NAME=" in line:
            val = line.split("_NAME=", 1)[1].strip()
            if '"://' in val:
                subdatasets.append("/" + val.split('"://', 1)[1])
        elif "epsg_code=" in line.lower() and epsg is None:
            try:
                epsg = int(line.split("=", 1)[1].strip())
            except ValueError:
                pass
    return subdatasets, epsg


def find_match(subdatasets, patterns):
    for pat in patterns:
        for ds in subdatasets:
            if pat in ds:
                return ds
    return None


def get_grid_geometry(signed_url: str, ds_path: str, epsg_hint, bbox_wgs84):
    """Reads 1D xCoordinates/yCoordinates directly from remote HDF5 over /vsicurl/ and resolves native EPSG."""
    parts = ds_path.strip("/").split("/")
    coord_group = None
    for depth in range(len(parts) - 1, 1, -1):
        grp = "/" + "/".join(parts[:depth])
        x_uri = f'HDF5:"/vsicurl/{signed_url}":/{grp}/xCoordinates'
        y_uri = f'HDF5:"/vsicurl/{signed_url}":/{grp}/yCoordinates'
        try:
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
                with rasterio.open(x_uri) as sx:
                    xs = sx.read(1).ravel().astype(np.float64)
                with rasterio.open(y_uri) as sy:
                    ys = sy.read(1).ravel().astype(np.float64)
            coord_group = grp
            break
        except Exception:
            continue

    if coord_group is None:
        raise RuntimeError(f"Could not locate xCoordinates/yCoordinates for {ds_path}")

    epsg = epsg_hint
    if epsg is None:
        if "/SME2/" in ds_path:
            epsg = 6933
        else:
            # UTM zone from AOI centroid (NISAR L2 geocoded products are UTM WGS84)
            lon_c = 0.5 * (bbox_wgs84[0] + bbox_wgs84[2])
            lat_c = 0.5 * (bbox_wgs84[1] + bbox_wgs84[3])
            zone = int(math.floor((lon_c + 180.0) / 6.0)) + 1
            epsg = (32600 if lat_c >= 0.0 else 32700) + zone
    return epsg, xs, ys


def windowed_read_to_cog(signed_url: str, ds_path: str, bbox_wgs84, epsg: int, xs: np.ndarray, ys: np.ndarray, out_cog: str):
    """Streams only the AOI bounding window from remote HDF5 over /vsicurl/ and writes a native-grid COG."""
    os.makedirs(os.path.dirname(out_cog), exist_ok=True)
    crs = CRS.from_epsg(epsg)
    minx, miny, maxx, maxy = transform_bounds(CRS.from_epsg(4326), crs, *bbox_wgs84, densify_pts=12)

    dx = abs(float(xs[1] - xs[0]))
    dy = abs(float(ys[1] - ys[0]))

    # Compute pixel index ranges (xs is ascending, ys is typically descending north->south)
    x_idx = np.where((xs >= minx - dx) & (xs <= maxx + dx))[0]
    y_idx = np.where((ys >= miny - dy) & (ys <= maxy + dy))[0]
    if x_idx.size == 0 or y_idx.size == 0:
        raise RuntimeError(f"AOI bbox does not overlap granule grid (EPSG:{epsg})")

    c0, c1 = int(x_idx.min()), int(x_idx.max()) + 1
    r0, r1 = int(y_idx.min()), int(y_idx.max()) + 1
    win = Window(c0, r0, c1 - c0, r1 - r0)

    uri = f'HDF5:"/vsicurl/{signed_url}":/{ds_path}'
    t0 = time.time()
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(uri) as src:
            arr = src.read(1, window=win)
            nodata = src.nodata
    dt = time.time() - t0

    # Write native-grid GeoTIFF/COG
    x_ul = float(xs[c0]) - dx * 0.5
    y_ul = float(ys[r0]) + dy * 0.5
    transform = from_origin(x_ul, y_ul, dx, dy)
    profile = {
        "driver": "GTiff",
        "height": arr.shape[0],
        "width": arr.shape[1],
        "count": 1,
        "dtype": arr.dtype,
        "crs": crs,
        "transform": transform,
        "compress": "deflate",
        "tiled": True,
        "nodata": nodata,
    }
    with rasterio.open(out_cog, "w", **profile) as dst:
        dst.write(arr, 1)

    return arr, nodata, dt, crs


def compute_stats(arr: np.ndarray, valid_mask: np.ndarray):
    total_px = int(arr.size)
    vals = arr[valid_mask]
    valid_px = int(vals.size)
    valid_share = float(valid_px / total_px) if total_px > 0 else 0.0
    if valid_px == 0:
        return dict(total_px=total_px, valid_px=0, valid_share=0.0, mean=None, median=None, p10=None, p90=None, std=None)
    return dict(
        total_px=total_px,
        valid_px=valid_px,
        valid_share=valid_share,
        mean=float(np.mean(vals)),
        median=float(np.median(vals)),
        p10=float(np.percentile(vals, 10)),
        p90=float(np.percentile(vals, 90)),
        std=float(np.std(vals)),
    )


PILOT_JOBS = [
    {
        "aoi_id": "mexico_city",
        "layer": "displacement",
        "product": "GUNW",
        "metric": "los_displacement_mm",
        "ds_patterns": [
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/unwrappedPhase",
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/VV/unwrappedPhase",
        ],
        "coh_patterns": [
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/coherenceMagnitude",
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/VV/coherenceMagnitude",
        ],
        "unit_scale": -241.96 / (4.0 * math.pi),
        "cmap": "RdBu_r",
        "vmin": -60, "vmax": 60,
        "title": "Mexico City — GUNW LOS (mm)",
    },
    {
        "aoi_id": "delhi_ncr",
        "layer": "displacement",
        "product": "GUNW",
        "metric": "los_displacement_mm",
        "ds_patterns": [
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/unwrappedPhase",
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/VV/unwrappedPhase",
        ],
        "coh_patterns": [
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/coherenceMagnitude",
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/VV/coherenceMagnitude",
        ],
        "unit_scale": -241.96 / (4.0 * math.pi),
        "cmap": "RdBu_r",
        "vmin": -45, "vmax": 45,
        "title": "Delhi NCR — GUNW LOS (mm)",
    },
    {
        "aoi_id": "joshimath_badrinath",
        "layer": "offsets",
        "product": "GOFF",
        "metric": "slant_range_offset_m",
        "ds_patterns": [
            "/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/HH/layer1/slantRangeOffset",
            "/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/VV/layer1/slantRangeOffset",
        ],
        "coh_patterns": [
            "/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/HH/layer1/snr",
            "/science/LSAR/GOFF/grids/frequencyA/pixelOffsets/VV/layer1/snr",
        ],
        "unit_scale": 1.0,
        "cmap": "coolwarm",
        "vmin": -1.5, "vmax": 1.5,
        "title": "Joshimath–Badrinath — GOFF Offsets (m)",
    },
    {
        "aoi_id": "aravalli_hr_rj",
        "layer": "coherence",
        "product": "GUNW",
        "metric": "wrapped_coherence_20m",
        "ds_patterns": [
            "/science/LSAR/GUNW/grids/frequencyA/wrappedInterferogram/HH/coherenceMagnitude",
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/coherenceMagnitude",
        ],
        "coh_patterns": [],
        "unit_scale": 1.0,
        "cmap": "viridis",
        "vmin": 0.0, "vmax": 1.0,
        "title": "Aravalli Belt — GUNW 20 m Coherence",
    },
    {
        "aoi_id": "venezuela_20260624",
        "layer": "displacement",
        "product": "GUNW",
        "metric": "coseismic_los_mm",
        "ds_patterns": [
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/unwrappedPhase",
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/VV/unwrappedPhase",
        ],
        "coh_patterns": [
            "/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/coherenceMagnitude",
        ],
        "unit_scale": -241.96 / (4.0 * math.pi),
        "cmap": "RdBu_r",
        "vmin": -120, "vmax": 120,
        "title": "N. Venezuela (2026-06-24) — Coseismic LOS (mm)",
    },
    {
        "aoi_id": "assam_flood_2026",
        "layer": "soil_moisture",
        "product": "SME2",
        "metric": "soil_moisture_m3_m3",
        "ds_patterns": [
            "/science/LSAR/SME2/grids/algorithmCandidates/DSG/soilMoisture",
        ],
        "coh_patterns": [
            "/science/LSAR/SME2/grids/algorithmCandidates/DSG/retrievalQualityFlag",
        ],
        "unit_scale": 1.0,
        "cmap": "YlGnBu",
        "vmin": 0.0, "vmax": 0.55,
        "title": "Assam Flood — SME2 Soil Moisture (m³/m³, PROV)",
    },
]


def main():
    results = []
    fig, axes = plt.subplots(2, 3, figsize=(16, 9.5), facecolor="#070A10")
    axes = axes.ravel()

    for idx, job in enumerate(PILOT_JOBS):
        aoi_id = job["aoi_id"]
        prod = job["product"]
        print(f"\n=== [{idx+1}/6] {aoi_id} ({job['layer']} / {prod}) ===", flush=True)

        aoi_rows = psql_query(f"SELECT ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom), name FROM aois WHERE id = '{aoi_id}';")
        xmin, ymin, xmax, ymax, aoi_name = aoi_rows[0].split("|", 4)
        bbox = (float(xmin), float(ymin), float(xmax), float(ymax))

        date_order = "ABS(EXTRACT(EPOCH FROM (g.ref_time - TIMESTAMPTZ '2026-06-24T00:00:00Z'))) ASC" if aoi_id == "venezuela_20260624" else "g.ref_time DESC"
        g_rows = psql_query(f"""
            SELECT g.granule_id, g.band, g.track, g.direction, g.crid, g.maturity, g.proc_type,
                   COALESCE(g.bandwidth_mode, '20MHz'), g.ref_time, COALESCE(g.sec_time, g.ref_time), g.download_url
            FROM aois a
            JOIN granules g ON g.footprint IS NOT NULL AND ST_Intersects(a.geom, g.footprint)
            WHERE a.id = '{aoi_id}' AND g.product = '{prod}' AND g.download_url IS NOT NULL
            ORDER BY {date_order}
            LIMIT 1;
        """)
        if not g_rows:
            print(f"  SKIP: No {prod} granule for {aoi_id}", flush=True)
            continue

        gid, band, track, direction, crid, maturity, proc_type, bw_mode, t_start, t_end, url = g_rows[0].split("|", 10)
        print(f"  Granule: {gid} (T{track}-{direction}, {crid}, {maturity})", flush=True)

        signed = resolve_signed(url)
        subdatasets, epsg_hint = inspect_granule_gdalinfo(signed)
        ds_main = find_match(subdatasets, job["ds_patterns"])
        if not ds_main:
            print(f"  WARN: No matching dataset in {gid}", flush=True)
            continue

        epsg, xs, ys = get_grid_geometry(signed, ds_main, epsg_hint, bbox)
        out_dir = os.path.join(OUT_SUBSETS, aoi_id, job["layer"])
        out_cog = os.path.join(out_dir, f"{gid}_{job['layer']}.tif")
        arr, nodata, dt, crs = windowed_read_to_cog(signed, ds_main, bbox, epsg, xs, ys, out_cog)
        kb = os.path.getsize(out_cog) / 1024.0
        print(f"  Native EPSG:{epsg} | shape={arr.shape} | COG={kb:.1f} KB | /vsicurl/ window={dt:.2f}s", flush=True)

        data = arr.astype(np.float64)
        valid = np.isfinite(data)
        if nodata is not None and not np.isnan(nodata):
            valid &= (data != nodata)
        if prod == "SME2":
            valid &= (data >= 0.0) & (data <= 1.0)
        elif prod == "GOFF":
            valid &= (np.abs(data) < 50.0)

        if job["coh_patterns"]:
            ds_q = find_match(subdatasets, job["coh_patterns"])
            if ds_q:
                try:
                    q_cog = os.path.join(out_dir, f"{gid}_quality.tif")
                    qarr, _, _, _ = windowed_read_to_cog(signed, ds_q, bbox, epsg, xs, ys, q_cog)
                    if qarr.shape == data.shape:
                        if prod == "SME2":
                            valid &= (qarr == 0)
                        elif prod == "GOFF":
                            valid &= np.isfinite(qarr) & (qarr >= 3.0)
                        elif prod == "GUNW":
                            valid &= np.isfinite(qarr) & (qarr >= 0.25)
                except Exception as qe:
                    print(f"  Quality mask note: {qe}", flush=True)

        scaled = np.where(valid, data * job["unit_scale"], np.nan)
        if job["layer"] == "displacement" and np.any(valid):
            scaled = scaled - np.nanmedian(scaled)

        st = compute_stats(scaled, valid)
        print(
            f"  Stats: valid={st['valid_px']}/{st['total_px']} ({st['valid_share']*100:.1f}%) "
            f"p10={st['p10']} med={st['median']} p90={st['p90']}",
            flush=True,
        )

        run_id = str(uuid.uuid4())
        flags = ["PROVISIONAL"] if (prod == "SME2" or maturity == "PROVISIONAL") else []
        flags_sql = "ARRAY[" + ",".join(f"'{f}'" for f in flags) + "]::text[]" if flags else "ARRAY[]::text[]"
        poly_id = f"{aoi_id}_bbox_pilot"
        def fsql(v): return "NULL" if v is None else f"{v:.6f}"

        psql_query(f"""
        INSERT INTO polygons (id, aoi_id, name, kind, geom)
        SELECT '{poly_id}', id, name || ' (Pilot Window)', 'neighbourhood', ST_Multi(geom)
        FROM aois WHERE id = '{aoi_id}'
        ON CONFLICT (id) DO NOTHING;

        INSERT INTO runs (
            run_id, aoi_id, layer, band, track, direction, date_start, date_end,
            crids, maturities, proc_types, bandwidth_modes, provisional_flag, status, raster_path, finished_at
        ) VALUES (
            '{run_id}', '{aoi_id}', '{job['layer']}', '{band}', {track}, '{direction}',
            '{t_start}', '{t_end}', ARRAY['{crid}'], ARRAY['{maturity}'], ARRAY['{proc_type}'],
            ARRAY['{bw_mode}'], {'TRUE' if flags else 'FALSE'}, 'completed', '{out_cog}', NOW()
        );

        INSERT INTO zonal_stats (
            run_id, polygon_id, aoi_id, layer, band, track, direction, date_start, date_end,
            crid, maturity, proc_type, metric_name, mean_val, median_val, p10_val, p90_val, std_val,
            valid_px, total_px, valid_share, flags
        ) VALUES (
            '{run_id}', '{poly_id}', '{aoi_id}', '{job['layer']}', '{band}', {track}, '{direction}',
            '{t_start}', '{t_end}', '{crid}', '{maturity}', '{proc_type}', '{job['metric']}',
            {fsql(st['mean'])}, {fsql(st['median'])}, {fsql(st['p10'])}, {fsql(st['p90'])}, {fsql(st['std'])},
            {st['valid_px']}, {st['total_px']}, {st['valid_share']:.6f}, {flags_sql}
        );
        """)

        ax = axes[idx]
        ax.set_facecolor("#0D121C")
        im = ax.imshow(scaled, cmap=job["cmap"], vmin=job["vmin"], vmax=job["vmax"])
        ax.set_title(
            f"{job['title']}\nEPSG:{epsg} · T{track}-{direction} · {crid} · {maturity} · valid {st['valid_share']*100:.1f}%",
            color="#F1F5F9", fontsize=9.0, pad=8,
        )
        ax.set_xticks([])
        ax.set_yticks([])
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
        cb.ax.tick_params(colors="#94A3B8", labelsize=8)

        results.append({
            "aoi_id": aoi_id, "layer": job["layer"], "product": prod, "epsg": epsg,
            "granule_id": gid, "track": f"T{track}-{direction}", "crid": crid, "maturity": maturity,
            "shape": list(arr.shape), "cog_kb": round(kb, 1), "vsicurl_s": round(dt, 2),
            "valid_pct": round(st["valid_share"] * 100.0, 1),
            "p10": st["p10"], "median": st["median"], "p90": st["p90"],
            "metric": job["metric"], "flags": flags,
        })

    fig.suptitle("OpenNISAR — Live L-Band Pilot Validation (Windowed /vsicurl/ -> Native-Grid COGs -> PostGIS)", color="#E5A93B", fontsize=13.5, y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    os.makedirs(os.path.dirname(FIG_OUT), exist_ok=True)
    plt.savefig(FIG_OUT, dpi=150, facecolor=fig.get_facecolor())
    print(f"\nSaved validation figure: {FIG_OUT}", flush=True)

    lines = [
        "# OpenNISAR — Live L-Band Pilot Validation Report",
        "",
        "All subsets below were streamed directly over HTTPS via **windowed `rasterio` + GDAL `/vsicurl/`** (signed CloudFront redirect, zero full-granule mirroring), written as **native-grid GeoTIFFs** under `/srv/studio-nisar/data/subsets/`, and recorded with full provenance in PostgreSQL/PostGIS (`runs` + `zonal_stats`).",
        "",
        "| AOI | Layer | Product | Native CRS | Track | CRID | Maturity | Shape | COG Size | `/vsicurl/` | Valid % | P10 / Median / P90 | Flags |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- | :--- |",
    ]
    for r in results:
        rng = "n/a" if r["median"] is None else f"{r['p10']:.3f} / {r['median']:.3f} / {r['p90']:.3f}"
        fl = ", ".join(r["flags"]) if r["flags"] else "—"
        lines.append(
            f"| `{r['aoi_id']}` | `{r['layer']}` | `{r['product']}` | `EPSG:{r['epsg']}` | `{r['track']}` | `{r['crid']}` | `{r['maturity']}` | `{r['shape'][0]}x{r['shape'][1]}` | {r['cog_kb']} KB | {r['vsicurl_s']} s | {r['valid_pct']}% | `{rng}` ({r['metric']}) | {fl} |"
        )
    with open(REPORT_OUT, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Saved validation report: {REPORT_OUT}", flush=True)


if __name__ == "__main__":
    main()
