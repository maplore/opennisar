"""Unit tests for OpenNISAR Any-Place Engine v2.1.0 (Commit 2 — all fail on v2.0.0, pass on v2.1.0)."""
import sys
import pathlib
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "services" / "anyplace"))
import core


def test_engine_version_in_cache_key():
    k20 = core.make_cache_key("displacement", [66.88, 30.11, 67.08, 30.29], "2026-06-17", "2026-12-26", engine_version="2.0.0")
    k21 = core.make_cache_key("displacement", [66.88, 30.11, 67.08, 30.29], "2026-06-17", "2026-12-26")
    assert core.ENGINE_VERSION == "2.2.1"
    assert k20 != k21


def test_antimeridian_split_no_clamping():
    # Taveuni, Fiji at 179.95 E with 15 km radius crosses 180 deg into Western Hemisphere
    bb, notes = core.normalize_place(lat=-16.83, lon=179.95, radius_km=15.0)
    w, s, e, n = bb
    assert w > 179.0 and e < -179.0, f"Expected crossing bbox, got {bb}"
    area = core.bbox_area_km2(bb)
    assert 800.0 < area < 1050.0, f"Unexpected crossing area: {area}"
    assert core._point_in_bbox(-16.83, 179.99, bb)
    assert core._point_in_bbox(-16.83, -179.99, bb)
    assert not core._point_in_bbox(-16.83, 0.0, bb)


def test_strict_date_and_swapped_coord_validation():
    with pytest.raises(ValueError, match="strictly earlier"):
        core.validate_date_window("2026-12-20", "2026-06-20")
    with pytest.raises(ValueError, match="future"):
        core.validate_date_window("2027-06-01", "2027-12-01")
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        core.validate_date_window("not-a-date", "2026-12-26")
    with pytest.raises(ValueError, match="swap lat and lon"):
        core.normalize_place(lat=106.8, lon=-6.12)


def test_dual_track_agreement_bangkok_lagos_kilauea_quetta():
    # 1. Bangkok: +16.4 +- 27.7 vs -51.4 +- 45.6 -> must NEVER say "agree"
    bkk_a = {"typical_median_mm_yr": 16.4, "uncertainty_mm_yr": 27.7, "peak_h3_7_cell": {"median_mm_yr": 40.0}, "h3_cells": []}
    bkk_d = {"typical_median_mm_yr": -51.4, "uncertainty_mm_yr": 45.6, "peak_h3_7_cell": {"median_mm_yr": -75.0}, "h3_cells": []}
    ag_bkk = core.classify_dual_track_agreement(bkk_a, bkk_d)
    assert ag_bkk["agreement_status"] in ("conflict", "can_t_tell"), ag_bkk

    # 2. Lagos: -12.3 +- 31.7 vs -78.9 +- 21.1 -> must NEVER say "agree"
    lag_a = {
        "typical_median_mm_yr": -12.3, "uncertainty_mm_yr": 31.7,
        "peak_h3_7_cell": {"median_mm_yr": -36.9},
        "h3_cells": [
            {"h3_index": f"c{i}", "headline_eligible": True, "median_mm_yr": v}
            for i, v in enumerate([10.0, -5.0, -15.0, 20.0, -34.0])
        ],
    }
    lag_d = {
        "typical_median_mm_yr": -78.9, "uncertainty_mm_yr": 21.1,
        "peak_h3_7_cell": {"median_mm_yr": -136.2},
        "h3_cells": [
            {"h3_index": f"c{i}", "headline_eligible": True, "median_mm_yr": v}
            for i, v in enumerate([-90.0, -110.0, -125.0, -85.0, -133.0])
        ],
    }
    ag_lag = core.classify_dual_track_agreement(lag_a, lag_d)
    assert ag_lag["agreement_status"] == "conflict", ag_lag

    # 3. Wide sigma cannot sneak a false "agree" (Owner Change #3)
    w_a = {"typical_median_mm_yr": 5.0, "uncertainty_mm_yr": 36.0, "peak_h3_7_cell": None, "h3_cells": []}
    w_d = {"typical_median_mm_yr": -5.0, "uncertainty_mm_yr": 36.0, "peak_h3_7_cell": None, "h3_cells": []}
    assert core.classify_dual_track_agreement(w_a, w_d)["agreement_status"] == "can_t_tell"

    # 4. Kilauea: +607 vs -211 -> conflict
    kil_a = {"typical_median_mm_yr": 110.0, "uncertainty_mm_yr": 40.0, "peak_h3_7_cell": {"median_mm_yr": 607.0}, "h3_cells": []}
    kil_d = {"typical_median_mm_yr": -40.0, "uncertainty_mm_yr": 44.6, "peak_h3_7_cell": {"median_mm_yr": -211.0}, "h3_cells": []}
    assert core.classify_dual_track_agreement(kil_a, kil_d)["agreement_status"] == "conflict"

    # 5. Clean agreement (Quetta city center / Mexico City)
    q_a = {
        "typical_median_mm_yr": -40.0, "uncertainty_mm_yr": 20.0,
        "peak_h3_7_cell": {"median_mm_yr": -108.0},
        "h3_cells": [
            {"h3_index": f"q{i}", "headline_eligible": True, "median_mm_yr": v, "valid_px": 700}
            for i, v in enumerate([-108.0, -70.0, -45.0, -25.0])
        ],
    }
    q_d = {
        "typical_median_mm_yr": -45.0, "uncertainty_mm_yr": 22.0,
        "peak_h3_7_cell": {"median_mm_yr": -119.0},
        "h3_cells": [
            {"h3_index": f"q{i}", "headline_eligible": True, "median_mm_yr": v, "valid_px": 750}
            for i, v in enumerate([-119.0, -75.0, -40.0, -20.0])
        ],
    }
    assert core.classify_dual_track_agreement(q_a, q_d)["agreement_status"] == "agree"


def test_dual_track_required_headline_cell_selection():
    # Quetta scenario: cell A is -195 on Asc only (0 on Desc); cell B is -108 Asc & -119 Desc -> cell B MUST win!
    asc = {
        "uncertainty_mm_yr": 20.0,
        "h3_cells": [
            {"h3_index": "fake_jump", "headline_eligible": True, "median_mm_yr": -195.8, "valid_px": 373},
            {"h3_index": "city_ctr", "headline_eligible": True, "median_mm_yr": -108.0, "valid_px": 799},
        ],
    }
    desc = {
        "uncertainty_mm_yr": 22.0,
        "h3_cells": [
            {"h3_index": "fake_jump", "headline_eligible": True, "median_mm_yr": +5.0, "valid_px": 400},
            {"h3_index": "city_ctr", "headline_eligible": True, "median_mm_yr": -119.4, "valid_px": 821},
        ],
    }
    chosen = core.select_dual_track_headline_cell(asc, desc, "A")
    assert chosen is not None and chosen["h3_index"] == "city_ctr"

    # If NO cell is supported by both tracks -> MUST return None (no headline!)
    desc_quiet = {
        "uncertainty_mm_yr": 22.0,
        "h3_cells": [
            {"h3_index": "fake_jump", "headline_eligible": True, "median_mm_yr": +2.0, "valid_px": 400},
            {"h3_index": "city_ctr", "headline_eligible": True, "median_mm_yr": +5.0, "valid_px": 821},
        ],
    }
    assert core.select_dual_track_headline_cell(asc, desc_quiet, "A") is None


def test_non_sigma_confidence_and_outlier_primary_reanchor():
    # Konya: single-track over 87% ESA WorldCover cropland -> MUST be LOW confidence even with tight sigma!
    konya_t = {
        "span_days": 168.0, "median_coherence": 0.64, "uncertainty_mm_yr": 22.0,
        "land_cover": {"available": True, "cropland_pct": 87.3},
        "uncertainty_breakdown": {"max_alt_ref_shift_mm_yr": 25.0},
    }
    conf, reasons = core.evaluate_confidence(konya_t, dual_geom=None)
    assert conf == "low" and any("cropland" in r for r in reasons)

    # Santorini: 60-day span < 90d -> MUST be LOW confidence!
    sant_t = {
        "span_days": 60.0, "median_coherence": 0.72, "uncertainty_mm_yr": 24.0,
        "land_cover": {"available": True, "cropland_pct": 5.0},
        "uncertainty_breakdown": {"max_alt_ref_shift_mm_yr": 10.0},
    }
    conf_s, reasons_s = core.evaluate_confidence(sant_t, dual_geom=None)
    assert conf_s == "low" and any("lt_90d" in r for r in reasons_s)

    # Eloy outlier primary ref: primary=0, alts=[+57.5, +43.8, +110.4] -> re-anchor to ensemble median!
    p0 = {"name": "P", "raw_median_mm_yr": -50.0, "center_lat": 32.5, "center_lon": -111.5, "outside_user_frac": 0.2}
    alts = [
        {"name": "A1", "raw_median_mm_yr": 7.5, "center_lat": 32.8, "center_lon": -111.3},
        {"name": "A2", "raw_median_mm_yr": -6.2, "center_lat": 32.2, "center_lon": -111.7},
        {"name": "A3", "raw_median_mm_yr": 60.4, "center_lat": 32.8, "center_lon": -111.7},
    ]
    new_p, new_alts, reanchored = core.reanchor_outlier_primary(p0, alts)
    assert reanchored is True
    assert new_p["name"] in ("A1", "A2")
    assert len(new_alts) == 3


def test_reviewed_comparison_note_jakarta():
    rm = [{"aoi_id": "jakarta_north", "metric": {"value": -0.3, "units": "mm", "statistic": "median_12d"}, "window": {"start": "2026-12-01", "end": "2026-12-13"}}]
    note = core.build_reviewed_comparison_note(rm, span_days=180.0, headline_val=-150.0, typical_val=-45.0)
    assert note is not None and "jakarta_north" in note and "longer multi-month" in note


def test_coastal_ramp_not_reanchored_and_jakarta_cell_consensus_no_false_conflict():
    p_cf = {"name": "P", "raw_median_mm_yr": 0.0, "center_lat": 40.95, "center_lon": 14.17, "outside_user_frac": 1.0}
    a_cf = [
        {"name": "E1", "raw_median_mm_yr": 69.0, "center_lat": 41.05, "center_lon": 14.35},
        {"name": "E2", "raw_median_mm_yr": 93.0, "center_lat": 40.98, "center_lon": 14.37},
        {"name": "E3", "raw_median_mm_yr": 71.0, "center_lat": 41.02, "center_lon": 14.36},
    ]
    np0, _, reanch = core.reanchor_outlier_primary(p_cf, a_cf)
    assert reanch is False and np0 is p_cf

    j_a = {
        "typical_median_mm_yr": 16.8, "uncertainty_mm_yr": 20.6,
        "peak_h3_7_cell": {"median_mm_yr": -128.1},
        "h3_cells": [{"h3_index": f"j{i}", "headline_eligible": True, "median_mm_yr": v} for i, v in enumerate([-128.1, -80.0, 20.0, 25.0, 30.0, 15.0, 22.0, 18.0])],
    }
    j_d = {
        "typical_median_mm_yr": 16.5, "uncertainty_mm_yr": 40.0,
        "peak_h3_7_cell": {"median_mm_yr": 73.1},
        "h3_cells": [{"h3_index": f"j{i}", "headline_eligible": True, "median_mm_yr": v} for i, v in enumerate([-110.0, -75.0, 30.0, 35.0, 73.1, 20.0, 28.0, 25.0])],
    }
    ag_j = core.classify_dual_track_agreement(j_a, j_d)
    assert ag_j["agreement_status"] != "conflict", ag_j


def test_v212_single_track_mostly_cropland_returns_cant_tell():
    # Item 1 (Konya): single usable track over >= 50% ESA WorldCover cropland MUST return can't tell (no headline)
    konya_t = {
        "land_cover": {"available": True, "cropland_pct": 89.3},
        "typical_median_mm_yr": -140.0,
        "uncertainty_mm_yr": 27.0,
    }
    refuse, pct = core.should_refuse_single_track_cropland(konya_t, dual_geom=None)
    assert refuse is True and pct == 89.3
    # Same farmland with BOTH Asc & Desc tracks is NOT refused by single-track rule
    refuse_dual, _ = core.should_refuse_single_track_cropland(konya_t, dual_geom={"agreement_status": "agree"})
    assert refuse_dual is False
    # Urban single-track (< 50% cropland) is NOT refused
    urban_t = {"land_cover": {"available": True, "cropland_pct": 12.0}}
    refuse_urb, _ = core.should_refuse_single_track_cropland(urban_t, dual_geom=None)
    assert refuse_urb is False


def test_v212_conflict_local_cluster_requires_agreeing_ring1_neighbors():
    import h3
    # Real Semarang-like coastal cell with 2 agreeing ring-1 neighbours and 0 conflicting neighbours -> PASSES as LOCAL
    c0 = "878d8eb48ffffff"
    nbrs = sorted(set(h3.grid_disk(c0, 1)) - {c0})
    n1, n2, n3 = nbrs[0], nbrs[1], nbrs[2]
    asc_sem = {
        "uncertainty_mm_yr": 33.1,
        "h3_cells": [
            {"h3_index": c0, "headline_eligible": True, "median_mm_yr": -113.0, "valid_px": 384},
            {"h3_index": n1, "headline_eligible": True, "median_mm_yr": -103.4, "valid_px": 731},
            {"h3_index": n2, "headline_eligible": True, "median_mm_yr": -95.0, "valid_px": 410},
        ],
    }
    desc_sem = {
        "uncertainty_mm_yr": 56.0,
        "h3_cells": [
            {"h3_index": c0, "headline_eligible": True, "median_mm_yr": -110.0, "valid_px": 334},
            {"h3_index": n1, "headline_eligible": True, "median_mm_yr": -101.6, "valid_px": 739},
            {"h3_index": n2, "headline_eligible": True, "median_mm_yr": -95.1, "valid_px": 399},
        ],
    }
    cand_sem = {"h3_index": c0, "median_mm_yr": -113.0}
    chk_sem = core.verify_local_cluster_in_conflict(asc_sem, desc_sem, cand_sem, comb_sig=65.1)
    assert chk_sem["passed"] is True and chk_sem["n_agreeing_neighbors"] >= 2 and chk_sem["n_conflicting_neighbors"] == 0

    # Kilauea-like isolated cell (0 agreeing neighbours, 1 opposing conflict neighbour) -> MUST FAIL (no headline!)
    k0 = "875d13958ffffff"
    kn = sorted(set(h3.grid_disk(k0, 1)) - {k0})
    asc_kil = {
        "uncertainty_mm_yr": 34.3,
        "h3_cells": [
            {"h3_index": k0, "headline_eligible": True, "median_mm_yr": 85.5, "valid_px": 420},
            {"h3_index": kn[0], "headline_eligible": True, "median_mm_yr": 154.2, "valid_px": 485},
        ],
    }
    desc_kil = {
        "uncertainty_mm_yr": 43.1,
        "h3_cells": [
            {"h3_index": k0, "headline_eligible": True, "median_mm_yr": 98.7, "valid_px": 410},
            {"h3_index": kn[0], "headline_eligible": True, "median_mm_yr": -120.0, "valid_px": 460},
        ],
    }
    chk_kil = core.verify_local_cluster_in_conflict(asc_kil, desc_kil, {"h3_index": k0, "median_mm_yr": 85.5}, comb_sig=55.1)
    assert chk_kil["passed"] is False


def test_v212_headline_eligible_false_whenever_no_confident_finding():
    import layers_extra
    cells = [
        {"h3_index": "a", "median_mm_yr": 112.2, "headline_eligible": True},
        {"h3_index": "b", "median_mm_yr": 40.0, "headline_eligible": True},
    ]
    pk = {"h3_index": "a", "median_mm_yr": 112.2, "headline_eligible": True}
    out_cells, out_pk = core.enforce_finding_headline_eligibility(cells, pk, has_confident_finding=False)
    assert all(c["headline_eligible"] is False for c in out_cells)
    assert out_pk["headline_eligible"] is False

    # Same invariant in layers_extra (offsets, coherence, backscatter, burnt_field)
    ex_cells = [{"h3_index": "x", "median_m": 1.1, "headline_eligible": True}]
    layers_extra.apply_finding_eligibility(ex_cells, has_confident_finding=False)
    assert ex_cells[0]["headline_eligible"] is False


def test_v212_coastal_all_east_ne_and_se_not_reanchored():
    # Exact Campi Flegrei T152D-F068 geometry: all 3 alts strictly east (spanning NE and SE)
    p_cf = {"name": "P", "raw_median_mm_yr": 0.0, "center_lat": 40.9564, "center_lon": 14.1704, "outside_user_frac": 1.0}
    a_cf = [
        {"name": "NE", "raw_median_mm_yr": 69.0, "center_lat": 41.0516, "center_lon": 14.3496},
        {"name": "SE1", "raw_median_mm_yr": 93.5, "center_lat": 40.8010, "center_lon": 14.3729},
        {"name": "SE2", "raw_median_mm_yr": 71.2, "center_lat": 40.6083, "center_lon": 14.3642},
    ]
    np0, _, reanch = core.reanchor_outlier_primary(p_cf, a_cf)
    assert reanch is False and np0 is p_cf


def test_v213_mountain_weather_guard_blocks_steep_terrain_and_elevation_tracking():
    # 1. Innsbruck-like: steep box (1657m), steep cell (273m), large ref dEl (-662m), r=-0.62 -> MUST trigger
    t_inn = {
        "terrain_weather": {
            "bbox_relief_m": 1657.0, "in_bbox_elev_vel_r": -0.62, "in_bbox_h3_elev_vel_r": -0.74,
            "weather_model_applied": False,
        },
        "h3_cells": [{"h3_index": "c1", "elev_relief_m": 273.0, "elev_diff_from_ref_m": -662.0}],
        "peak_h3_7_cell": {"h3_index": "c1", "elev_relief_m": 273.0, "elev_diff_from_ref_m": -662.0},
    }
    g_inn = core.evaluate_mountain_weather_guard([t_inn], {"h3_index": "c1"}, weather_model_applied=False)
    assert g_inn["triggered"] is True and len(g_inn["reasons"]) >= 3

    # 2. Mount Fuji-like: low linear r (-0.11) on symmetric cone, but box_rel=1147m, cell_rel=593m, dEl=+2356m -> MUST trigger
    t_fuji = {
        "terrain_weather": {
            "bbox_relief_m": 1147.0, "in_bbox_elev_vel_r": -0.11, "in_bbox_h3_elev_vel_r": 0.04,
            "weather_model_applied": False,
        },
        "h3_cells": [{"h3_index": "f1", "elev_relief_m": 593.0, "elev_diff_from_ref_m": 2356.0}],
        "peak_h3_7_cell": {"h3_index": "f1", "elev_relief_m": 593.0, "elev_diff_from_ref_m": 2356.0},
    }
    g_fuji = core.evaluate_mountain_weather_guard([t_fuji], {"h3_index": "f1"}, weather_model_applied=False)
    assert g_fuji["triggered"] is True

    # 3. Sakurajima-like coastal volcano: box_rel=597m (<600m!), cell_rel=658m, dEl=+429m -> MUST trigger
    t_sak = {
        "terrain_weather": {
            "bbox_relief_m": 597.0, "in_bbox_elev_vel_r": -0.34, "in_bbox_h3_elev_vel_r": -0.36,
            "weather_model_applied": False,
        },
        "h3_cells": [{"h3_index": "s1", "elev_relief_m": 658.0, "elev_diff_from_ref_m": 429.0}],
        "peak_h3_7_cell": {"h3_index": "s1", "elev_relief_m": 658.0, "elev_diff_from_ref_m": 429.0},
    }
    g_sak = core.evaluate_mountain_weather_guard([t_sak], {"h3_index": "s1"}, weather_model_applied=False)
    assert g_sak["triggered"] is True

    # 4. Hilly terrain (420m relief) where velocity strongly tracks elevation (|r|=0.58) -> MUST trigger
    t_hill = {
        "terrain_weather": {
            "bbox_relief_m": 420.0, "in_bbox_elev_vel_r": 0.58, "in_bbox_h3_elev_vel_r": 0.61,
            "weather_model_applied": False,
        },
        "h3_cells": [{"h3_index": "h1", "elev_relief_m": 80.0, "elev_diff_from_ref_m": 120.0}],
        "peak_h3_7_cell": {"h3_index": "h1", "elev_relief_m": 80.0, "elev_diff_from_ref_m": 120.0},
    }
    g_hill = core.evaluate_mountain_weather_guard([t_hill], {"h3_index": "h1"}, weather_model_applied=False)
    assert g_hill["triggered"] is True

    # 5. Flat/low-relief basins (Mexico City 8m, Porterville 47m, Campi Flegrei 181m, Tehran 86m, Mashhad 179m) -> MUST NOT trigger
    for name, brel, crel, delv, rpix, rh3 in [
        ("mexico", 8.0, 3.0, -293.0, 0.48, 0.75),
        ("campi_flegrei", 181.0, 96.0, -71.0, -0.36, -0.71),
        ("porterville", 47.0, 19.0, -150.0, -0.23, -0.34),
        ("mashhad", 179.0, 37.0, -318.0, 0.41, 0.28),
    ]:
        t_flat = {
            "terrain_weather": {
                "bbox_relief_m": brel, "in_bbox_elev_vel_r": rpix, "in_bbox_h3_elev_vel_r": rh3,
                "weather_model_applied": False,
            },
            "h3_cells": [{"h3_index": "b1", "elev_relief_m": crel, "elev_diff_from_ref_m": delv}],
            "peak_h3_7_cell": {"h3_index": "b1", "elev_relief_m": crel, "elev_diff_from_ref_m": delv},
        }
        g_flat = core.evaluate_mountain_weather_guard([t_flat], {"h3_index": "b1"}, weather_model_applied=False)
        assert g_flat["triggered"] is False, f"{name} should not trigger: {g_flat}"

    # 6. With ECMWF IFS 3D applied: extreme alpine 1657m STILL guarded, while resolved 900m terrain (r=-0.08) passes!
    g_era5_alp = core.evaluate_mountain_weather_guard([t_inn], {"h3_index": "c1"}, weather_model_applied=True)
    assert g_era5_alp["triggered"] is True
    t_bing = {
        "terrain_weather": {"bbox_relief_m": 950.0, "in_bbox_elev_vel_r": -0.08, "in_bbox_h3_elev_vel_r": -0.15, "in_bbox_elev_vel_slope_mm_yr_km": -18.0, "weather_model_applied": True},
        "h3_cells": [{"h3_index": "m1", "elev_relief_m": 420.0, "elev_diff_from_ref_m": 166.0}],
        "peak_h3_7_cell": {"h3_index": "m1", "elev_relief_m": 420.0, "elev_diff_from_ref_m": 166.0},
    }
    g_era5_ok = core.evaluate_mountain_weather_guard([t_bing], {"h3_index": "m1"}, weather_model_applied=True)
    assert g_era5_ok["triggered"] is False


def test_v220_gauss_markov_campi_flegrei_rione_terra_and_nairobi_primary_snr():
    # Campi Flegrei: Rione Terra (Asc +109.9 +-23.2, Desc +69.5 +-41.4) MUST outrank Bacoli (Asc +85.3, Desc +97.0)
    cf_a = {
        "uncertainty_mm_yr": 23.2,
        "h3_cells": [
            {"h3_index": "rione_terra", "headline_eligible": True, "median_mm_yr": 109.9, "valid_px": 214},
            {"h3_index": "bacoli", "headline_eligible": True, "median_mm_yr": 85.3, "valid_px": 484},
        ],
    }
    cf_d = {
        "uncertainty_mm_yr": 41.4,
        "h3_cells": [
            {"h3_index": "rione_terra", "headline_eligible": True, "median_mm_yr": 69.5, "valid_px": 209},
            {"h3_index": "bacoli", "headline_eligible": True, "median_mm_yr": 97.0, "valid_px": 431},
        ],
    }
    best = core.select_dual_track_headline_cell(cf_a, cf_d, "A")
    assert best is not None and best["h3_index"] == "rione_terra", best

    # Nairobi-like: primary track (D, sig=28.4) peak is +55.8 (1.96 sigma < 2.0) -> MUST NOT qualify!
    nb_a = {"uncertainty_mm_yr": 34.6, "h3_cells": [{"h3_index": "n1", "headline_eligible": True, "median_mm_yr": 97.3, "valid_px": 505}]}
    nb_d = {"uncertainty_mm_yr": 28.4, "h3_cells": [{"h3_index": "n1", "headline_eligible": True, "median_mm_yr": 55.8, "valid_px": 517}]}
    assert core.select_dual_track_headline_cell(nb_a, nb_d, "D") is None


def test_v220_orchard_cropland_guard_and_long_reviewed_note():
    # El Nido / Merced flat orchard+cropland sub-annual positive bias -> MUST refuse
    el_nido = {
        "land_cover": {"available": True, "cropland_pct": 34.7, "tree_pct": 39.4, "built_pct": 3.4},
        "terrain_weather": {"bbox_relief_m": 30.0},
        "span_days": 168.0,
        "typical_median_mm_yr": 90.4,
        "uncertainty_mm_yr": 44.3,
    }
    refuse, _ = core.should_refuse_seasonal_orchard_cropland_bias(el_nido, {"combined_sigma_mm_yr": 85.8})
    assert refuse is True

    # Porterville (negative typical -97 mm/yr, tight sigma 17) -> NOT refused
    pv = {
        "land_cover": {"available": True, "cropland_pct": 26.4, "tree_pct": 45.0, "built_pct": 5.0},
        "terrain_weather": {"bbox_relief_m": 46.0},
        "span_days": 156.0,
        "typical_median_mm_yr": -97.0,
        "uncertainty_mm_yr": 17.1,
    }
    refuse_pv, _ = core.should_refuse_seasonal_orchard_cropland_bias(pv, {"combined_sigma_mm_yr": 88.0})
    assert refuse_pv is False

    # Longer full-year reviewed record reconciliation (Porterville 348d vs 156d)
    rm = [{"aoi_id": "san_joaquin_ca", "metric": {"value": -103.0, "units": "mm/yr", "statistic": "median_corridor"}, "window": {"start": "2025-12-30", "end": "2026-12-13"}}]
    note = core.build_reviewed_comparison_note(rm, span_days=156.0, headline_val=-245.9, typical_val=-97.0)
    assert note is not None and "348-day" in note and "san_joaquin_ca" in note


def test_v221_weather_era5_skips_flat_basin_with_tall_outer_halo():
    import numpy as np
    import weather_era5
    h, w = 40, 40
    in_user = np.zeros((h, w), dtype=bool)
    in_user[10:30, 10:30] = True
    elev = np.full((h, w), 3200.0, dtype=np.float32)  # tall mountain halo (1000m higher)
    elev[in_user] = 2235.0 + np.linspace(0.0, 20.0, int(in_user.sum()), dtype=np.float32)
    vel = np.full((h, w), -100.0, dtype=np.float32)
    v1, v2, info = weather_era5.apply_ecmwf_ifs_troposphere(vel, vel.copy(), elev, in_user, [], 19.43, -99.07)
    assert info["applied"] is False
    assert info["rejected_reason"] == "low_in_bbox_relief_lt_200m"
    assert info["relief_m"] <= 25.0 and info["halo_relief_m"] >= 900.0
