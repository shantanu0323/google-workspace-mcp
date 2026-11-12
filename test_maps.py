"""Offline tests for the Maps spending guard, cache and request tiers.

Run: uv run python -m unittest test_maps
No network calls are made — Google, Nominatim and OSRM are mocked.
"""

import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import maps_budget as budget
import tools_places as tp

HOTEL = {"name": "Hotel", "lat": 44.44, "lng": 26.10}
NEAR = {"name": "Near", "lat": 44.432, "lng": 26.10}
FAR = {"name": "Far", "lat": 44.60, "lng": 26.08}


def _dist_km(a, b):
    return math.dist((a["lat"], a["lng"]), (b["lat"], b["lng"])) * 111


class FakeAPIs:
    """Records every outgoing request and answers with distance-based times."""

    def __init__(self):
        self.google = []
        self.osrm = 0
        self.nominatim = 0

    def google_call(self, url, field_mask, body=None):
        self.google.append({"url": url, "mask": field_mask, "body": body})
        if "distanceMatrix" in url:
            o = body["origins"][0]["waypoint"]["location"]["latLng"]
            speed = {"WALK": 5, "TRANSIT": 20}[body["travelMode"]]
            out = []
            for k, d in enumerate(body["destinations"]):
                ll = d["waypoint"]["location"]["latLng"]
                km = (
                    math.dist(
                        (o["latitude"], o["longitude"]),
                        (ll["latitude"], ll["longitude"]),
                    )
                    * 111
                )
                out.append(
                    {
                        "destinationIndex": k,
                        "duration": f"{int(km / speed * 3600)}s",
                        "condition": "ROUTE_EXISTS",
                    }
                )
            return out
        if "searchText" in url:
            return {
                "places": [
                    {
                        "id": "abc",
                        "displayName": {"text": "X"},
                        "location": {"latitude": 1, "longitude": 2},
                    }
                ]
            }
        if "/places/" in url:
            return {
                "displayName": {"text": "X"},
                "regularOpeningHours": {"weekdayDescriptions": ["Monday: 9–17"]},
            }
        if "computeRoutes" in url:
            return {"routes": []}
        raise AssertionError(url)

    def http_json(self, req, label):
        if label == "OSRM":
            self.osrm += 1
            coords = req.full_url.split("/driving/")[1].split("?")[0].split(";")
            pts = [tuple(map(float, c.split(",")))[::-1] for c in coords]
            q = dict(p.split("=") for p in req.full_url.split("?")[1].split("&"))
            src = [int(x) for x in q["sources"].split(";")]
            dst = [int(x) for x in q["destinations"].split(";")]
            return {
                "code": "Ok",
                "durations": [
                    [math.dist(pts[s], pts[d]) * 111 / 35 * 3600 for d in dst]
                    for s in src
                ],
            }
        if label == "Nominatim":
            self.nominatim += 1
            return [
                {
                    "name": "Lipscani",
                    "display_name": "Lipscani, Bucharest",
                    "lat": "44.43",
                    "lon": "26.10",
                    "category": "highway",
                }
            ]
        raise AssertionError(label)


class MapsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        state = Path(self.tmp.name)
        self.patches = [
            mock.patch.object(budget, "STATE_DIR", state),
            mock.patch.object(budget, "USAGE_FILE", state / "maps_usage.json"),
            mock.patch.object(budget, "CACHE_DIR", state / "cache"),
            mock.patch.object(tp, "_api_key", lambda: "test"),
        ]
        self.api = FakeAPIs()
        self.patches += [
            mock.patch.object(tp, "_google", self.api.google_call),
            mock.patch.object(tp, "_http_json", self.api.http_json),
            mock.patch.object(tp.time, "sleep", lambda s: None),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def used(self, sku):
        return budget.usage_report()["skus"][sku]["used"]

    # Guard

    def test_guard_blocks_at_half_of_free_cap_without_recording(self):
        budget.charge("place_details_enterprise", 500)
        with self.assertRaises(budget.BudgetExceeded):
            budget.charge("place_details_enterprise", 1)
        self.assertEqual(self.used("place_details_enterprise"), 500)

    def test_guard_blocks_before_any_request_is_sent(self):
        budget.charge("place_details_enterprise", 500)
        with self.assertRaises(budget.BudgetExceeded):
            tp.places_opening_hours("X", 1.0, 2.0, place_id="abc")
        self.assertEqual([c for c in self.api.google if "/places/" in c["url"]], [])

    def test_usage_resets_each_month(self):
        budget.charge("text_search_pro", 10)
        data = json.loads(budget.USAGE_FILE.read_text())
        data["month"] = "2000-01"
        budget.USAGE_FILE.write_text(json.dumps(data))
        self.assertEqual(self.used("text_search_pro"), 0)

    # Places

    def test_search_uses_osm_first_and_never_google(self):
        r = json.loads(tp.places_search("Strada Lipscani, Bucharest"))
        self.assertEqual(r["source"], "osm")
        self.assertEqual(self.api.google, [])

    def test_google_search_uses_pro_fields_only(self):
        tp.places_search("x", source="google")
        mask = self.api.google[0]["mask"]
        self.assertNotIn("OpeningHours", mask)
        self.assertEqual(self.used("text_search_pro"), 1)

    def test_opening_hours_uses_free_id_lookup_then_one_enterprise_call(self):
        tp.places_opening_hours("Therme", 44.6, 26.08)
        self.assertEqual(self.api.google[0]["mask"], "places.id")
        self.assertEqual(self.used("place_details_enterprise"), 1)
        tp.places_opening_hours("Therme", 44.6, 26.08)
        self.assertEqual(len(self.api.google), 2, "second call should be cached")

    # Routes

    def test_optimizer_tiers_and_sources(self):
        r = json.loads(
            tp.maps_optimize_route(
                HOTEL, [NEAR, FAR], date="2026-11-15", utc_offset_hours=2
            )
        )
        modes = {c["body"]["travelMode"] for c in self.api.google if c["body"]}
        self.assertEqual(modes, {"WALK", "TRANSIT"})
        for c in self.api.google:
            self.assertNotIn(
                "routingPreference", c["body"], "no traffic-aware (Pro) calls"
            )
        self.assertGreater(self.api.osrm, 0)
        self.assertTrue(r["feasible"])

    def test_optimizer_skips_unneeded_pairs(self):
        tp.maps_optimize_route(
            HOTEL, [NEAR, FAR], date="2026-11-15", utc_offset_hours=2
        )
        walk = sum(
            len(c["body"]["destinations"])
            for c in self.api.google
            if c["body"] and c["body"]["travelMode"] == "WALK"
        )
        # start→2 places, place→other place, place→end = 2 + 2 + 2
        self.assertEqual(walk, 6)
        transit = sum(
            len(c["body"]["destinations"])
            for c in self.api.google
            if c["body"] and c["body"]["travelMode"] == "TRANSIT"
        )
        self.assertLess(transit, walk, "transit only for legs too long to walk")

    def test_one_place_day_needs_two_legs(self):
        tp.maps_optimize_route(HOTEL, [FAR])
        walk = sum(len(c["body"]["destinations"]) for c in self.api.google)
        self.assertEqual(walk, 2)

    def test_rerun_is_fully_cached(self):
        tp.maps_optimize_route(
            HOTEL, [NEAR, FAR], date="2026-11-15", utc_offset_hours=2
        )
        calls, osrm = len(self.api.google), self.api.osrm
        r = json.loads(
            tp.maps_optimize_route(
                HOTEL, [NEAR, FAR], date="2026-11-15", utc_offset_hours=2
            )
        )
        self.assertEqual(len(self.api.google), calls)
        self.assertEqual(self.api.osrm, osrm)
        self.assertEqual(r["usage"]["walk"]["paid_elements"], 0)

    def test_taxi_factor_applied(self):
        r = json.loads(
            tp.maps_route_matrix([HOTEL, FAR], mode="DRIVE", taxi_time_factor=1.0)
        )
        base = r["legs"][0]["minutes"]
        r = json.loads(
            tp.maps_route_matrix([HOTEL, FAR], mode="DRIVE", taxi_time_factor=2.0)
        )
        self.assertAlmostEqual(r["legs"][0]["minutes"], base * 2, delta=1)

    def test_dry_run_sends_nothing(self):
        r = json.loads(tp.maps_optimize_route(HOTEL, [NEAR, FAR], dry_run=True))
        self.assertEqual(r["google_route_matrix_elements"]["walk"], 6)
        self.assertEqual(self.api.google, [])
        self.assertEqual(self.api.osrm, 0)

    def test_matrix_batch_blocked_as_a_whole(self):
        budget.charge("route_matrix_essentials", 4_996)
        with self.assertRaises(budget.BudgetExceeded):
            tp.maps_optimize_route(HOTEL, [NEAR, FAR])
        self.assertEqual(self.api.google, [])

    def test_transit_directions_cached(self):
        tp.maps_transit_directions(HOTEL, FAR, departure_time="2026-11-15T08:00:00Z")
        tp.maps_transit_directions(HOTEL, FAR, departure_time="2026-11-15T08:00:00Z")
        self.assertEqual(self.used("compute_routes_essentials"), 1)


if __name__ == "__main__":
    unittest.main()
