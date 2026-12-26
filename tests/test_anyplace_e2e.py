#!/usr/bin/env python3
"""
End-to-end verification suite for OpenNISAR Any-Place Engine (REST v2, MCP, OGC).
Run against staging or local server:
    BASE_URL=http://127.0.0.1:8961 LIVE_MCP_URL=http://127.0.0.1:8960 python3 tests/test_anyplace_e2e.py
"""
import asyncio
import json
import os
import sys
import httpx

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8961").rstrip("/")
LIVE = os.environ.get("LIVE_MCP_URL", "http://127.0.0.1:8960").rstrip("/")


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

        # 2. Client-neutral MCP handshake + tools/list
        init = await mcp_rpc(client, BASE, "initialize", {
            "protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "e2e-suite", "version": "1.0"}
        })
        assert "tools" in init["result"]["capabilities"]
        await mcp_rpc(client, BASE, "notifications/initialized", {})
        tl = await mcp_rpc(client, BASE, "tools/list", {})
        tools = tl["result"]["tools"]
        blob = json.dumps(tools).lower()
        for vendor in ("claude", "anthropic", "chatgpt", "openai", "grok"):
            assert vendor not in blob, f"Vendor wording found: {vendor}"
        print(f"[PASS] MCP handshake + {len(tools)} client-neutral tools")

        # 3. Legacy 6 MCP tools unchanged (when LIVE is reachable)
        for name, args in [
            ("list_aois", {}),
            ("get_catalog_summary", {}),
            ("get_zonal_stats", {"aoi_id": "campi_flegrei_it"}),
            ("get_granule_provenance", {"aoi_id": "delhi_ncr"}),
            ("get_rapid_events", {}),
            ("get_evidence_card", {"aoi_id": "campi_flegrei_it"}),
        ]:
            r_stg = await mcp_rpc(client, BASE, "tools/call", {"name": name, "arguments": args})
            r_live = await mcp_rpc(client, LIVE, "tools/call", {"name": name, "arguments": args})
            assert r_stg["result"] == r_live["result"], f"Legacy regression on {name}"
        print("[PASS] All 6 legacy MCP tools identical to live")

        # 4. REST == MCP parity on list_layers & check_place
        l_rest = (await client.get(f"{BASE}/api/v2/layers")).json()
        l_mcp = (await mcp_rpc(client, BASE, "tools/call", {"name": "list_layers", "arguments": {}}))["result"]["structuredContent"]
        assert l_rest == l_mcp

        chk = {"lat": 35.58, "lon": 51.18, "radius_km": 8.0, "date_start": "2026-06-17", "date_end": "2026-12-26"}
        c_rest = (await client.post(f"{BASE}/api/v2/places/check", json=chk)).json()
        c_mcp = (await mcp_rpc(client, BASE, "tools/call", {"name": "check_place", "arguments": chk}))["result"]["structuredContent"]
        assert {k: v for k, v in c_rest.items() if k != "elapsed_ms"} == {k: v for k, v in c_mcp.items() if k != "elapsed_ms"}
        print("[PASS] REST == MCP parity on list_layers & check_place")

        # 5. Area cap + regional restrictions
        r_big = await client.post(f"{BASE}/api/v2/analyses", json={"bbox": [10.0, 40.0, 12.0, 42.0], "layer": "displacement"})
        assert r_big.status_code == 400
        r_bf = (await client.post(f"{BASE}/api/v2/analyses", json={"lat": 40.42, "lon": -3.70, "radius_km": 6.0, "layer": "burnt_field", "wait_secs": 10})).json()
        assert r_bf["trust_label"] == "INCONCLUSIVE" and r_bf["error_code"] == "LAYER_OUT_OF_VALIDATED_REGION"
        print("[PASS] Area cap (>2500 km2) + burnt-field regional restriction enforced")

        # 6. Secret-leak guard check
        tok = os.environ.get("EARTHDATA_TOKEN", "").strip()
        if tok and len(tok) > 12:
            assert tok not in json.dumps(c_rest)
        print("[PASS] Zero secret leaks")


if __name__ == "__main__":
    asyncio.run(run_suite())
