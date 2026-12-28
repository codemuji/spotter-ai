"""Unit tests for checkpoint math, summaries, and recommendation ordering."""

import unittest
from datetime import datetime, timedelta, timezone

from core.checkpoints import (
    checkpoints_for_route,
    eta_for_checkpoint,
    haversine_miles,
)
from core.planner import (
    MAX_LOAD_LB,
    parse_departure,
    parse_load_lb,
    validate_request,
)
from core.recommend import rank_routes, summarize_checkpoints


def line_geometry(lat0, lon0, lat1, lon1, steps=20):
    """Straight LineString from (lat0,lon0) to (lat1,lon1)."""
    coords = []
    for i in range(steps + 1):
        f = i / steps
        coords.append(
            [
                lon0 + f * (lon1 - lon0),
                lat0 + f * (lat1 - lat0),
            ]
        )
    return {"type": "LineString", "coordinates": coords}


class TestHaversine(unittest.TestCase):
    def test_one_degree_latitude(self):
        # 1 deg latitude ~ 69.09 statute miles.
        self.assertAlmostEqual(
            haversine_miles(0, 0, 1, 0), 69.09, delta=0.1
        )

    def test_same_point_zero(self):
        self.assertEqual(haversine_miles(41.8, -87.6, 41.8, -87.6), 0.0)


class TestCheckpoints(unittest.TestCase):
    def test_spacing_and_endpoint(self):
        # ~69.09 mi north; spacing 20 -> 20,40,60 + endpoint ~69.09.
        geom = line_geometry(0, 0, 1, 0)
        dist = haversine_miles(0, 0, 1, 0)
        cps = checkpoints_for_route(geom, dist, 20)
        miles = [cp["miles_from_start"] for cp in cps]
        self.assertEqual(miles[:3], [20.0, 40.0, 60.0])
        self.assertAlmostEqual(miles[-1], round(dist, 2), places=1)
        self.assertGreater(cps[-1]["lat"], cps[0]["lat"])

    def test_exact_multiple_appends_endpoint(self):
        # Two points exactly 10 "scaled" miles apart via distance arg.
        geom = line_geometry(0, 0, 0, 0.2)  # ~13.8 mi raw
        cps = checkpoints_for_route(geom, 10.0, 5.0)
        miles = [cp["miles_from_start"] for cp in cps]
        self.assertEqual(miles, [5.0, 10.0])
        # Endpoint sits at final vertex.
        self.assertAlmostEqual(cps[-1]["lat"], 0.0, places=5)
        self.assertAlmostEqual(cps[-1]["lon"], 0.2, places=5)

    def test_distance_shorter_than_spacing(self):
        geom = line_geometry(0, 0, 0, 0.1)
        cps = checkpoints_for_route(geom, 8.0, 25.0)
        self.assertEqual(len(cps), 1)
        self.assertEqual(cps[0]["miles_from_start"], 8.0)

    def test_empty_geometry(self):
        self.assertEqual(
            checkpoints_for_route({"coordinates": []}, 100, 25), []
        )
        self.assertEqual(
            checkpoints_for_route(
                {"coordinates": [[0, 0]]}, 100, 25
            ),
            [],
        )

    def test_scaling_matches_osrm_distance(self):
        # Haversine total (~13.8mi) differs from OSRM distance (10mi);
        # checkpoints must span the OSRM distance exactly.
        geom = line_geometry(0, 0, 0, 0.2)
        cps = checkpoints_for_route(geom, 10.0, 5.0)
        self.assertAlmostEqual(cps[-1]["miles_from_start"], 10.0)


class TestEta(unittest.TestCase):
    def test_proportional_eta(self):
        dep = datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc)
        eta = eta_for_checkpoint(dep, 50.0, 100.0, 4 * 3600)
        self.assertEqual(eta, dep + timedelta(hours=2))

    def test_zero_distance_returns_departure(self):
        dep = datetime(2026, 12, 29, 8, 0, tzinfo=timezone.utc)
        self.assertEqual(
            eta_for_checkpoint(dep, 0.0, 0.0, 3600), dep
        )


class TestSummaries(unittest.TestCase):
    def _cps(self, miles, risks):
        return [
            {"miles_from_start": m, "risk": r}
            for m, r in zip(miles, risks)
        ]

    def test_segment_miles_sum_to_distance(self):
        cps = self._cps([25, 50, 75, 100], ["low"] * 4)
        s = summarize_checkpoints(cps, 100.0)
        total = (
            s["low_miles"]
            + s["moderate_miles"]
            + s["high_miles"]
            + s["severe_miles"]
            + s["no_travel_miles"]
        )
        self.assertAlmostEqual(total, 100.0, places=2)

    def test_halfway_ownership(self):
        # Two checkpoints at miles 25 and 100: boundary is their midpoint
        # 62.5, so first owns [0, 62.5], second owns [62.5, 100].
        cps = self._cps([25, 100], ["severe", "low"])
        s = summarize_checkpoints(cps, 100.0)
        self.assertAlmostEqual(s["severe_miles"], 62.5, places=2)
        self.assertAlmostEqual(s["low_miles"], 37.5, places=2)

    def test_average_risk_weighted(self):
        cps = self._cps([25, 50, 75, 100], ["low", "high", "low", "low"])
        s = summarize_checkpoints(cps, 100.0)
        # high owns [37.5, 62.5] -> 25 mi at rank 2 -> avg 0.5
        self.assertAlmostEqual(s["average_risk"], 0.5, places=2)

    def test_no_checkpoints(self):
        s = summarize_checkpoints([], 100.0)
        self.assertEqual(s["severe_miles"], 0.0)
        self.assertEqual(s["average_risk"], 0.0)


class TestRankRoutes(unittest.TestCase):
    def _route(self, rid, severe, high, nt, avg, dur):
        return {
            "id": rid,
            "duration_minutes": dur,
            "summary": {
                "severe_miles": severe,
                "high_miles": high,
                "no_travel_miles": nt,
                "average_risk": avg,
            },
        }

    def test_no_travel_dominates(self):
        routes = [
            self._route("a", 0.0, 0.0, 50.0, 1.0, 600),
            self._route("b", 10.0, 10.0, 0.0, 2.0, 700),
        ]
        ordered, rec, _ = rank_routes(routes)
        self.assertEqual(rec["id"], "b")

    def test_sort_order_severe_high_avg_duration(self):
        routes = [
            self._route("slow", 5.0, 0.0, 0.0, 1.0, 800),
            self._route("best", 1.0, 50.0, 0.0, 2.0, 700),
            self._route("mid", 5.0, 0.0, 0.0, 1.0, 600),
        ]
        ordered, rec, _ = rank_routes(routes)
        self.assertEqual(rec["id"], "best")
        self.assertEqual(ordered[1]["id"], "mid")
        self.assertEqual(ordered[2]["id"], "slow")

    def test_reason_mentions_no_travel(self):
        routes = [
            self._route("a", 1.0, 2.0, 3.0, 1.5, 600),
        ]
        _, rec, reason = rank_routes(routes)
        self.assertIn("no-travel", reason)

    def test_reason_mentions_duration_on_risk_tie(self):
        routes = [
            self._route("slow", 0.0, 0.0, 0.0, 0.0, 900),
            self._route("fast", 0.0, 0.0, 0.0, 0.0, 600),
        ]
        _, rec, reason = rank_routes(routes)
        self.assertEqual(rec["id"], "fast")
        self.assertIn("equal", reason)
        self.assertIn("fastest", reason)

    def test_reason_not_tie_when_risk_differs(self):
        routes = [
            self._route("a", 0.0, 0.0, 0.0, 0.0, 600),
            self._route("b", 1.0, 0.0, 0.0, 0.5, 500),
        ]
        _, rec, reason = rank_routes(routes)
        self.assertEqual(rec["id"], "a")
        self.assertIn("lowest severe-weather exposure", reason)


class TestValidation(unittest.TestCase):
    def test_valid_request(self):
        out = validate_request(
            {
                "origin": "Chicago",
                "destination": "Denver",
                "departure_iso": "2026-12-29T08:00:00Z",
                "load_lb": 40000,
                "spacing_miles": 25,
            }
        )
        self.assertEqual(out[0], "Chicago")
        self.assertEqual(out[2].tzinfo, timezone.utc)

    def test_missing_fields(self):
        with self.assertRaises(Exception):
            validate_request({})

    def test_bad_departure(self):
        with self.assertRaises(Exception):
            validate_request(
                {
                    "origin": "a",
                    "destination": "b",
                    "departure_iso": "not-a-date",
                    "load_lb": 1,
                    "spacing_miles": 10,
                }
            )

    def test_parse_departure_z(self):
        dt = parse_departure("2026-12-29T08:00:00Z")
        self.assertEqual(dt.tzinfo, timezone.utc)


class TestLoadValidation(unittest.TestCase):
    def test_valid_loads(self):
        for value in (0, 10000, 40000, MAX_LOAD_LB, "30000.5"):
            with self.subTest(load_lb=value):
                self.assertEqual(parse_load_lb(value), float(value))

    def test_rejects_bad_loads(self):
        for value in (
            None,
            "abc",
            -1,
            float("nan"),
            float("inf"),
            float("-inf"),
            MAX_LOAD_LB + 1,
            10**12,
        ):
            with self.subTest(load_lb=value):
                with self.assertRaises(Exception):
                    parse_load_lb(value)

    def test_validate_request_rejects_nan_load(self):
        with self.assertRaises(Exception):
            validate_request(
                {
                    "origin": "a",
                    "destination": "b",
                    "departure_iso": "2026-12-29T08:00:00",
                    "load_lb": float("nan"),
                    "spacing_miles": 25,
                }
            )

    def test_validate_request_rejects_nan_spacing(self):
        with self.assertRaises(Exception):
            validate_request(
                {
                    "origin": "a",
                    "destination": "b",
                    "departure_iso": "2026-12-29T08:00:00",
                    "load_lb": 1000,
                    "spacing_miles": float("nan"),
                }
            )


if __name__ == "__main__":
    unittest.main()
