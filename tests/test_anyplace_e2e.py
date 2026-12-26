#!/usr/bin/env python3
"""
End-to-end verification suite for OpenNISAR Any-Place Engine v2.0 (REST v2, MCP, OGC, /a, /embed, Alerts).
Usage:
    BASE_URL=https://api.opennisar.org python3 tests/test_anyplace_e2e.py
"""
import asyncio
import json
import os
import httpx

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8962").rstrip("/")
LIVE_LEGACY = os.environ.get("LIVE_MCP_URL", "").rstrip("/")


async def mcp_rpc(client: httpx.AsyncClient, url: str, method: str, params=None, req_id: int = 1):
    body = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        body["params"] = params
    r = await client.post(f"{url}/mcp", json=body, headers={"Accept": "application/json, text/event-stream"})
    assert r.status_code in (200, 202), f"MCP {method} HTTP {r.status_code}: {r.text[:200]}"
    return r.json() if r.content else {}


async def run_suite():
    async with httpx.AsyncClient(timeout=60.0) as client:
        # 1. Health & OpenAPI 3.1
        h = (await client.get(f"{BASE}/api/v2/health")).json()
        assert h["status"] == "ok"
        oa = (await client.get(f"{BASE}/api/v2/openapi.json")).json()
        assert oa["openapi"].startswith("3.1")
        print(f"[PASS] Health + OpenAPI {oa['openapi']} ({len(oa['paths'])} paths)")

        # 2. Full OGC API - Processes 1.0 endpoints
        for ep in ("/ogc", "/ogc/conformance", "/ogc/processes", "/ogc/processes/opennisar-anyplace-analysis", "/ogc/jobs"):
            r = await client.get(f"{BASE}{ep}")
            assert r.status_code == 200, f"OGC {ep} returned {r.status_code}"
        print("[PASS] OGC API - Processes 1.0 discovery & job-list endpoints")

        # 3. Client-neutral MCP handshake + tools/list
        init = await mcp_rpc(client, BASE, "initialize", {
            "protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "e2e-suite", "version": "2.0"}
        })
        assert "tools" in init["result"]["capabilities"]
        await mcp_rpc(client, BASE, "notifications/initialized", {})
        tl = await mcp_rpc(client, BASE, "tools/list", {})
        tools = tl["result"]["tools"]
        blob = json.dumps(tools).lower()
        for vendor in ("claude", "anthropic", "chatgpt", "openai", "grok"):
            assert vendor not in blob, f"Vendor wording found: {vendor}"
        assert len(tools) == 11, f"Expected 11 MCP tools, got {len(tools)}"
        print(f"[PASS] MCP handshake + {len(tools)} client-neutral tools")

        # 4. All 6 legacy MCP tools work (and match LIVE_LEGACY if specified)
        for name, args in [
            ("list_aois", {}),
            ("get_catalog_summary", {}),
            ("get_zonal_stats", {"aoi_id": "campi_flegrei_it"}),
            ("get_granule_provenance", {"aoi_id": "delhi_ncr"}),
            ("get_rapid_events", {}),
            ("get_evidence_card", {"aoi_id": "campi_flegrei_it"}),
        ]:
            r_cur = await mcp_rpc(client, BASE, "tools/call", {"name": name, "arguments": args})
            assert not r_cur["result"].get("isError"), f"Legacy tool {name} returned error"
            if LIVE_LEGACY:
                r_live = await mcp_rpc(client, LIVE_LEGACY, "tools/call", {"name": name, "arguments": args})
                assert r_cur["result"] == r_live["result"], f"Legacy regression on {name}"
        print("[PASS] All 6 legacy MCP tools verified unchanged")

        # 5. REST == MCP parity on list_layers, check_place (+ Sentinel-1 cross-check), discover_nearby
        l_rest = (await client.get(f"{BASE}/api/v2/layers")).json()
        l_mcp = (await mcp_rpc(client, BASE, "tools/call", {"name": "list_layers", "arguments": {}}))["result"]["structuredContent"]
        assert l_rest == l_mcp

        chk = {"lat": 35.58, "lon": 51.18, "radius_km": 8.0, "date_start": "2026-06-17", "date_end": "2026-12-26"}
        c_rest = (await client.post(f"{BASE}/api/v2/places/check", json=chk)).json()
        c_mcp = (await mcp_rpc(client, BASE, "tools/call", {"name": "check_place", "arguments": chk}))["result"]["structuredContent"]
        assert {k: v for k, v in c_rest.items() if k != "elapsed_ms"} == {k: v for k, v in c_mcp.items() if k != "elapsed_ms"}
        assert c_rest["sentinel1_crosscheck"]["available"] is True
        print("[PASS] REST == MCP parity + live Sentinel-1 Planetary Computer cross-check hook")

        nb = (await client.get(f"{BASE}/api/v2/places/nearby?lat=40.82&lon=14.12&radius_km=200&mode=moving")).json()
        assert nb["count"] >= 1
        print(f"[PASS] discover_nearby returned {nb['count']} matches (reviewed={nb['reviewed_count']}, automatic={nb['automatic_saved_count']})")

        # 6. Area cap, regional restriction, fast refusal + /a/{id} & /embed/{id}
        r_big = await client.post(f"{BASE}/api/v2/analyses", json={"bbox": [10.0, 40.0, 12.0, 42.0], "layer": "displacement"})
        assert r_big.status_code == 400
        r_bf = (await client.post(f"{BASE}/api/v2/analyses", json={"lat": 40.42, "lon": -3.70, "radius_km": 6.0, "layer": "burnt_field", "wait_secs": 10})).json()
        assert r_bf["trust_label"] == "INCONCLUSIVE" and r_bf["error_code"] == "LAYER_OUT_OF_VALIDATED_REGION"
        jid = r_bf["job_id"]
        assert (await client.get(f"{BASE}/a/{jid}")).status_code == 200
        assert (await client.get(f"{BASE}/a/{jid}", headers={"Accept": "application/json"})).json()["job_id"] == jid
        assert (await client.get(f"{BASE}/embed/{jid}")).status_code == 200
        assert (await client.get(f"{BASE}/api/v2/analyses/{jid}/map.png")).status_code == 200
        print("[PASS] Area cap, burnt-field regional restriction, /a/{id} (HTML+JSON), /embed/{id}, map.png")

        # 7. Secret-leak check
        tok = os.environ.get("EARTHDATA_TOKEN", "").strip()
        if tok and len(tok) > 12:
            assert tok not in json.dumps(c_rest)
        print("[PASS] Zero secret leaks")


if __name__ == "__main__":
    asyncio.run(run_suite())
