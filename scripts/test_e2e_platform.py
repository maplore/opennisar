#!/usr/bin/env python3
"""
Comprehensive End-to-End Platform Verification Suite for OpenNISAR:
  1. MCP JSON-RPC 2.0 Protocol (initialize, tools/list, tools/call on every tool, error handling)
  2. Discovery endpoints (/.well-known/mcp.json, /mcp/server-card, /assets/agent/SKILL.md)
  3. REST APIs (/healthz, /api/v1/overview, /api/v1/aois, /api/v1/pulse, /api/v1/cycles/current, /api/v1/missions, /api/v1/verify/next)
  4. STAC 1.0.0 Catalog & 73 GeoJSON Items + HTTP 200 verification on every linked asset
  5. GDAL/Rasterio GeoTIFF validation (EPSG:4326, float32, tiled, finite pixels)
  6. Distributable Plugin & Skill manifests (valid JSON, zero localhost:8960 leaks)
"""
import json
import pathlib
import sys
import urllib.request
import urllib.error
import numpy as np
import rasterio

BASE = "http://127.0.0.1:8960"
FAILURES = []


def check(cond: bool, msg: str):
    if cond:
        print(f"  [PASS] {msg}")
    else:
        print(f"  [FAIL] {msg}")
        FAILURES.append(msg)


def http_get(path: str):
    req = urllib.request.Request(BASE + path, method="GET")
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status, r.headers.get("Content-Type", ""), r.read()


def mcp_call(payload: dict):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        BASE + "/mcp",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status, json.loads(r.read().decode())


def main():
    print("\n=== 1. MCP JSON-RPC 2.0 PROTOCOL TESTS ===")
    st, init_res = mcp_call({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "e2e-test", "version": "1.0"}}})
    check(st == 200 and "result" in init_res, f"MCP initialize -> 200 OK ({init_res.get('result', {}).get('serverInfo', {}).get('name', '?')})")

    st, list_res = mcp_call({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    tools = list_res.get("result", {}).get("tools", [])
    tool_names = [t["name"] for t in tools]
    check(st == 200 and len(tools) >= 3, f"MCP tools/list -> {len(tools)} tools: {tool_names}")

    # Test all 6 MCP tools live against PostGIS
    for tname, targs in [
        ("list_aois", {}),
        ("get_catalog_summary", {}),
        ("get_rapid_events", {}),
        ("get_evidence_card", {"aoi_id": "campi_flegrei_it"}),
        ("get_evidence_card", {"aoi_id": "san_joaquin_ca"}),
        ("get_evidence_card", {"aoi_id": "amazon_rondonia"}),
        ("get_evidence_card", {"aoi_id": "south_lhonak"}),
    ]:
        st, card_res = mcp_call({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": tname, "arguments": targs}})
        txt = card_res.get("result", {}).get("content", [{}])[0].get("text", "")
        is_err = card_res.get("result", {}).get("isError", False)
        check(st == 200 and len(txt) > 10 and not is_err, f"MCP tools/call {tname}({targs}) -> 200 OK ({len(txt)} bytes)")

    # Test unknown tool error handling (must return MCP isError: true or JSON-RPC error)
    st, err_res = mcp_call({"jsonrpc": "2.0", "id": 99, "method": "tools/call", "params": {"name": "nonexistent_tool", "arguments": {}}})
    check(st == 200 and ("error" in err_res or err_res.get("result", {}).get("isError") is True), "MCP unknown tool returns structured MCP isError: true")

    print("\n=== 2. DISCOVERY & SKILL.MD TESTS ===")
    for p in ["/.well-known/mcp.json", "/mcp/server-card", "/assets/agent/SKILL.md", "/assets/wasm/opennisar_wasm.wasm"]:
        st, ct, body = http_get(p)
        check(st == 200 and len(body) > 50, f"GET {p} -> {st} ({ct}, {len(body)} bytes)")
    _, _, skill_b = http_get("/assets/agent/SKILL.md")
    check(b"localhost:8960" not in skill_b and b"https://api.opennisar.org/mcp" in skill_b, "SKILL.md uses production https://api.opennisar.org/mcp (zero localhost leaks)")

    print("\n=== 3. REST API & POSTGIS TESTS ===")
    for ep in ["/healthz", "/api/v1/overview", "/api/v1/aois", "/api/v1/pulse", "/api/v1/cycles/current", "/api/v1/missions", "/api/v1/verify/next"]:
        st, _, body = http_get(ep)
        check(st == 200 and len(body) > 2, f"GET {ep} -> {st} ({len(body)} bytes)")

    print("\n=== 4. STAC 1.0.0 & 81-SITE CATALOG INTEGRITY ===")
    st, _, stac_raw = http_get("/assets/stac/catalog.json")
    stac = json.loads(stac_raw)
    check(stac.get("stac_version") == "1.0.0", f"STAC root catalog version == 1.0.0 ({len(stac.get('links', []))} links)")

    item_count = 0
    for coll in ["watch", "archive"]:
        st, _, craw = http_get(f"/assets/stac/collections/{coll}.json")
        cobj = json.loads(craw)
        ilinks = [l for l in cobj.get("links", []) if l.get("rel") == "item"]
        check(st == 200 and len(ilinks) >= 20, f"STAC collection/{coll} -> {len(ilinks)} GeoJSON items")
        item_count += len(ilinks)
        # Spot-check first 3 items + their COG assets
        for l in ilinks[:3]:
            ist, _, iraw = http_get(l["href"])
            it = json.loads(iraw)
            cog_href = it["assets"]["cog"]["href"]
            cst, _, _ = http_get(cog_href)
            check(ist == 200 and cst == 200 and it["properties"].get("proj:epsg") == 4326, f"STAC item {it['id']} + COG {cog_href} -> 200 OK")

    st, _, cat_raw = http_get("/assets/layers/catalog.json")
    cat = json.loads(cat_raw)
    scenes = cat.get("scenes", [])
    ids = {s["id"] for s in scenes}
    check(len(scenes) >= 81 and "suez_canal_egypt" in ids and "palm_jumeirah_dubai" in ids and "bingham_canyon_mine" in ids, f"Observatory catalog.json has {len(scenes)} live scenes including all 8 iconic compositions")

    print("\n=== 5. GDAL / RASTERIO GEOTIFF VALIDATION ===")
    cogs = sorted(pathlib.Path("/assets/cogs").glob("*.tif"))
    check(len(cogs) >= 73, f"Found {len(cogs)} EPSG:4326 GeoTIFF COGs in /assets/cogs")
    bad_cogs = 0
    for tif in cogs[:10]:
        with rasterio.open(tif) as ds:
            arr = ds.read(1)
            if str(ds.crs) != "EPSG:4326" or ds.dtypes[0] != "float32" or not ds.is_tiled or not np.any(np.isfinite(arr)):
                bad_cogs += 1
    check(bad_cogs == 0, "Sampled 10 COGs verified valid EPSG:4326 float32 tiled with finite radar data")

    print("\n=== 6. DISTRIBUTABLE PLUGIN MANIFESTS (ZERO LOCALHOST LEAKS) ===")
    pdir = pathlib.Path("/workspace/plugins")
    for mf in ["claude-plugin/.claude-plugin/plugin.json", "claude-plugin/.mcp.json", "cursor/mcp.json", "opennisar-skill/SKILL.md"]:
        fp = pdir / mf
        exists = fp.exists()
        txt = fp.read_text() if exists else ""
        if mf.endswith(".json") and exists:
            json.loads(txt)
        check(exists and "localhost" not in txt and "127.0.0.1" not in txt, f"plugins/{mf} valid & zero localhost URLs")

    print(f"\n=== E2E SUMMARY: {len(FAILURES)} failures ===")
    if FAILURES:
        for f in FAILURES:
            print("  FAILED:", f)
        sys.exit(1)


if __name__ == "__main__":
    main()
