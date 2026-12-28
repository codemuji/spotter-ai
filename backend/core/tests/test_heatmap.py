"""Unit tests for heatmap grid, bbox parsing, and hourly risk payload."""

import unittest
from datetime import datetime, timedelta, timezone

from core.errors import PlanError
from core.heatmap import (
    HOURS,
    grid_points,
    hourly_risks,
    parse_bbox,
)


def make_forecast(n_hours=120, wind=10.0, rain=0.0, snow=0.0):
    start = datetime(2026, 12, 28, 0, 0, tzinfo=timezone.utc)
    return {
        "times": [start + timedelta(hours=i) for i in range(n_hours)],
        "wind": [wind] * n_hours,
        "rain": [rain] * n_hours,
        "snow": [snow] * n_hours,
    }


class TestGridPoints(unittest.TestCase):
    def test_cap_respected(self):
        pts = grid_points((-104.0, 39.0, -100.0, 41.0))
        self.assertLessEqual(len(pts), 120)
        self.assertGreater(len(pts), 80)

    def test_inside_bbox(self):
        min_lon, min_lat, max_lon, max_lat = -104.0, 39.0, -100.0, 41.0
        for lat, lon in grid_points((min_lon, min_lat, max_lon, max_lat)):
            self.assertTrue(min_lat <= lat <= max_lat)
            self.assertTrue(min_lon <= lon <= max_lon)

    def test_covers_edges(self):
        pts = grid_points((-100.0, 40.0, -99.0, 41.0), cap=4)
        lats = {p[0] for p in pts}
        lons = {p[1] for p in pts}
        self.assertIn(40.0, lats)
        self.assertIn(41.0, lats)
        self.assertIn(-100.0, lons)
        self.assertIn(-99.0, lons)

    def test_invalid_spans(self):
        with self.assertRaises(PlanError):
            grid_points((-100.0, 40.0, -100.0, 41.0))
        with self.assertRaises(PlanError):
            grid_points((-100.0, 41.0, -99.0, 40.0))

    def test_extreme_aspects_stay_capped_and_nonempty(self):
        # Very wide bbox: aspect huge -> previously cols > cap -> rows 0.
        for bbox in (
            (-180.0, 0.0, 180.0, 1.0),
            (-180.0, 0.0, 180.0, 0.001),
            (-180.0, -89.0, 180.0, 89.0),
            (0.0, -89.0, 0.001, 89.0),
        ):
            with self.subTest(bbox=bbox):
                pts = grid_points(bbox)
                self.assertGreater(len(pts), 0)
                self.assertLessEqual(len(pts), 120)


class TestParseBBox(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(
            parse_bbox("-104.9,39.5,-104.5,40.0"),
            (-104.9, 39.5, -104.5, 40.0),
        )

    def test_bad_inputs(self):
        for bad in (None, "", "1,2,3", "a,b,c,d", "200,0,201,1", "0,91,1,92", "1,0,0,1"):
            with self.subTest(bbox=bad):
                with self.assertRaises(PlanError):
                    parse_bbox(bad)


class TestHourlyRisks(unittest.TestCase):
    def test_length_and_hour_zero(self):
        now = datetime(2026, 12, 28, 10, 30, tzinfo=timezone.utc)
        forecast = make_forecast()
        risks = hourly_risks(forecast, now)
        self.assertEqual(len(risks), HOURS)
        # Hour 0 = hour containing now (10:00) -> all calm -> low.
        self.assertTrue(all(r == "low" for r in risks))

    def test_hour_index_alignment(self):
        now = datetime(2026, 12, 28, 10, 30, tzinfo=timezone.utc)
        forecast = make_forecast()
        # Make hour 10 high wind, neighbours calm.
        idx = 10
        forecast["wind"][idx] = 60.0
        risks = hourly_risks(forecast, now)
        self.assertEqual(risks[0], "no_travel")
        self.assertEqual(risks[1], "low")

    def test_load_applied(self):
        now = datetime(2026, 12, 28, 10, 30, tzinfo=timezone.utc)
        forecast = make_forecast(wind=50.0)  # severe band
        calm = hourly_risks(forecast, now, load_lb=20000)
        heavy = hourly_risks(forecast, now, load_lb=30001)
        self.assertTrue(all(r == "severe" for r in calm))
        self.assertTrue(all(r == "no_travel" for r in heavy))

    def test_short_forecast_pads(self):
        now = datetime(2026, 12, 28, 10, 30, tzinfo=timezone.utc)
        forecast = make_forecast(n_hours=12)
        risks = hourly_risks(forecast, now)
        self.assertEqual(len(risks), HOURS)

    def test_empty_forecast_errors(self):
        with self.assertRaises(PlanError):
            hourly_risks(
                {"times": [], "wind": [], "rain": [], "snow": []},
                datetime.now(timezone.utc),
            )


if __name__ == "__main__":
    unittest.main()
