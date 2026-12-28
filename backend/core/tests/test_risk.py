"""Boundary tests for core.risk per spotter-devin-docs/03-RISK-RULES.md.

Covers every threshold listed in the spec plus the load-weight rules and
the worst-of-three combination logic.
"""

import unittest

from core.risk import (
    RISK_LEVELS,
    assess_risk,
    rain_risk,
    risk_rank,
    snow_risk,
    wind_risk,
)

# Calm baseline: all three weather factors low.
CALM = dict(wind_mph=0.0, rain_in_hr=0.0, snow_in_hr=0.0)
LIGHT_LOAD = 10000  # below every load threshold


class TestWindBoundaries(unittest.TestCase):
    """Wind: <25 low, 25-34 moderate, 35-44 high, 45-54 severe, >=55 no-travel."""

    def test_boundaries(self):
        cases = [
            (0.0, "low"),
            (24.9, "low"),
            (25.0, "moderate"),
            (34.9, "moderate"),
            (35.0, "high"),
            (44.9, "high"),
            (45.0, "severe"),
            (54.9, "severe"),
            (55.0, "no_travel"),
            (80.0, "no_travel"),
        ]
        for wind, expected in cases:
            with self.subTest(wind_mph=wind):
                self.assertEqual(wind_risk(wind), expected)


class TestRainBoundaries(unittest.TestCase):
    """Rain: <0.10 low, 0.10-0.25 moderate, 0.25-0.50 high, 0.50-1.00 severe, >1.00 no-travel."""

    def test_boundaries(self):
        cases = [
            (0.0, "low"),
            (0.09, "low"),
            (0.10, "moderate"),
            (0.24, "moderate"),
            (0.25, "high"),
            (0.49, "high"),
            (0.50, "severe"),
            (1.00, "severe"),
            (1.01, "no_travel"),
            (2.0, "no_travel"),
        ]
        for rain, expected in cases:
            with self.subTest(rain_in_hr=rain):
                self.assertEqual(rain_risk(rain), expected)


class TestSnowBoundaries(unittest.TestCase):
    """Snow: <0.5 low, 0.5-1.0 moderate, 1.0-2.0 high, 2.0-3.0 severe, >3.0 no-travel."""

    def test_boundaries(self):
        cases = [
            (0.0, "low"),
            (0.49, "low"),
            (0.5, "moderate"),
            (0.99, "moderate"),
            (1.0, "high"),
            (1.99, "high"),
            (2.0, "severe"),
            (3.0, "severe"),
            (3.01, "no_travel"),
            (5.0, "no_travel"),
        ]
        for snow, expected in cases:
            with self.subTest(snow_in_hr=snow):
                self.assertEqual(snow_risk(snow), expected)


class TestLoadRules(unittest.TestCase):
    """Load: wind>=55 no-travel any load; 45-54 & >30000 no-travel;
    35-44 & >40000 severe."""

    def test_wind_55_plus_any_load_is_no_travel(self):
        for load in (0, 10000, 30000, 40000, 60000):
            with self.subTest(load_lb=load):
                self.assertEqual(
                    assess_risk(55.0, 0.0, 0.0, load), "no_travel"
                )
                self.assertEqual(
                    assess_risk(70.0, 0.0, 0.0, load), "no_travel"
                )

    def test_wind_45_to_54_load_boundaries(self):
        # 30000 lb exactly -> stays severe; 30001 -> no-travel.
        for wind in (45.0, 50.0, 54.9):
            with self.subTest(wind_mph=wind, load_lb=30000):
                self.assertEqual(
                    assess_risk(wind, 0.0, 0.0, 30000), "severe"
                )
            with self.subTest(wind_mph=wind, load_lb=30001):
                self.assertEqual(
                    assess_risk(wind, 0.0, 0.0, 30001), "no_travel"
                )

    def test_wind_45_to_54_light_load_stays_severe(self):
        for load in (0, 29999, 30000):
            with self.subTest(load_lb=load):
                self.assertEqual(
                    assess_risk(50.0, 0.0, 0.0, load), "severe"
                )

    def test_wind_35_to_44_load_boundaries(self):
        # 40000 lb exactly -> stays high; 40001 -> severe.
        for wind in (35.0, 40.0, 44.9):
            with self.subTest(wind_mph=wind, load_lb=40000):
                self.assertEqual(
                    assess_risk(wind, 0.0, 0.0, 40000), "high"
                )
            with self.subTest(wind_mph=wind, load_lb=40001):
                self.assertEqual(
                    assess_risk(wind, 0.0, 0.0, 40001), "severe"
                )

    def test_wind_35_to_44_mid_load_stays_high(self):
        for load in (0, 30001, 35000, 40000):
            with self.subTest(load_lb=load):
                self.assertEqual(
                    assess_risk(40.0, 0.0, 0.0, load), "high"
                )

    def test_load_rules_do_not_apply_below_35_wind(self):
        # Even a huge load with light wind is governed by weather only.
        for wind in (0.0, 24.9, 34.9):
            with self.subTest(wind_mph=wind):
                self.assertEqual(
                    assess_risk(wind, 0.0, 0.0, 80000), "low"
                    if wind < 25.0
                    else "moderate"
                )


class TestWorstOfThree(unittest.TestCase):
    """Checkpoint risk = worst of wind, rain, snow, then load applied."""

    def test_worst_of_three_wins(self):
        # Rain severe beats calm wind/snow.
        self.assertEqual(
            assess_risk(10.0, 0.75, 0.2, LIGHT_LOAD), "severe"
        )
        # Snow no-travel beats moderate wind/rain.
        self.assertEqual(
            assess_risk(30.0, 0.15, 4.0, LIGHT_LOAD), "no_travel"
        )
        # Wind high beats low rain/snow.
        self.assertEqual(
            assess_risk(40.0, 0.05, 0.3, LIGHT_LOAD), "high"
        )

    def test_calm_conditions_low(self):
        self.assertEqual(
            assess_risk(**CALM, load_lb=LIGHT_LOAD), "low"
        )

    def test_load_never_downgrades_worse_weather(self):
        # Wind 40 + heavy rain already severe; load rule says severe, stays severe.
        self.assertEqual(
            assess_risk(40.0, 0.75, 0.0, 45000), "severe"
        )
        # Wind 50 + torrential rain already no-travel; stays no-travel.
        self.assertEqual(
            assess_risk(50.0, 1.5, 0.0, 10000), "no_travel"
        )

    def test_load_escalates_within_wind_band(self):
        # 45-54 mph severe weather + >30000 lb -> no-travel even with calm rain/snow.
        self.assertEqual(
            assess_risk(50.0, 0.0, 0.0, 30001), "no_travel"
        )
        # 35-44 mph high weather + >40000 lb -> severe.
        self.assertEqual(
            assess_risk(40.0, 0.0, 0.0, 40001), "severe"
        )


class TestRiskRank(unittest.TestCase):
    def test_levels_ordered(self):
        self.assertEqual(
            RISK_LEVELS,
            ("low", "moderate", "high", "severe", "no_travel"),
        )

    def test_risk_rank_monotonic(self):
        ranks = [risk_rank(level) for level in RISK_LEVELS]
        self.assertEqual(ranks, sorted(ranks))


if __name__ == "__main__":
    unittest.main()
