"""Unit tests for Commit 3 (server.py + geocoder.py — fail on v2.0.0, pass on v2.1.2)."""
import os
import sys
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
if os.environ.get("OPENNISAR_EXTRA_PYDEPS"):
    sys.path.insert(0, os.environ["OPENNISAR_EXTRA_PYDEPS"])
sys.path.insert(0, str(ROOT / "services" / "anyplace"))

import geocoder
import server


class TestServerAndGeocoderV21(unittest.TestCase):
    def test_local_geocoder_handles_cities_landmarks_non_english_and_ambiguity(self):
        # Unambiguous city & landmark
        r_sem = geocoder.resolve_place("Semarang")
        self.assertEqual(r_sem["status"], "ok")
        self.assertEqual(r_sem["matched"]["country"], "Indonesia")
        self.assertEqual(r_sem["provider"], "local_geonames")

        # Non-English alias ("México" must resolve to Mexico City, NOT small Philippines town!)
        r_mex = geocoder.resolve_place("México")
        self.assertEqual(r_mex["status"], "ok")
        self.assertEqual(r_mex["matched"]["country"], "Mexico")

        # Cyrillic & German & Turkish
        self.assertEqual(geocoder.resolve_place("Київ")["matched"]["country"], "Ukraine")
        self.assertEqual(geocoder.resolve_place("München")["matched"]["country"], "Germany")
        self.assertEqual(geocoder.resolve_place("İstanbul")["matched"]["country"], "Turkey")

        # Ambiguous multi-country name MUST return AMBIGUOUS_PLACE with candidates
        r_sj = geocoder.resolve_place("San Jose")
        self.assertEqual(r_sj["status"], "ambiguous")
        self.assertEqual(r_sj["error_code"], "AMBIGUOUS_PLACE")
        self.assertGreaterEqual(len(r_sj["candidates"]), 2)

        # Disambiguated with country resolves cleanly
        r_sjcr = geocoder.resolve_place("San Jose, Costa Rica")
        self.assertEqual(r_sjcr["status"], "ok")
        self.assertEqual(r_sjcr["matched"]["country"], "Costa Rica")

        # Nonexistent place returns PLACE_NOT_FOUND
        r_none = geocoder.resolve_place("Xyzzyplughland")
        self.assertEqual(r_none["status"], "not_found")
        self.assertEqual(r_none["error_code"], "PLACE_NOT_FOUND")

    def test_server_schemas_and_mcp_capabilities(self):
        # Place field accepted on REST request models
        req = server.PlaceCheckRequest(place="Semarang, Indonesia")
        self.assertEqual(req.place, "Semarang, Indonesia")
        areq = server.AnalysisRequest(place="Quetta", layer="displacement")
        self.assertEqual(areq.place, "Quetta")

        # MCP tools include `place` parameter on check_place, request_analysis, discover_nearby
        by_name = {t["name"]: t for t in server.ANYPLACE_MCP_TOOLS}
        for tname in ("check_place", "request_analysis", "discover_nearby"):
            self.assertIn("place", by_name[tname]["inputSchema"]["properties"])

        # Server version is 2.1.2
        self.assertEqual(server.app.version, "2.2.1")


if __name__ == "__main__":
    unittest.main()
