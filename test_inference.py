"""
test_inference.py
Unit tests for the statistical inference layer, against an isolated
temporary SQLite DB (same pattern as test_recommender.py). Uses fixed,
hand-picked data (verified independently against scipy.stats before being
hardcoded here) rather than randomized data, so significance outcomes are
deterministic instead of occasionally flaky. TrendTestCase simulates many
lifts from a fixed seed, so it is deterministic too.

Run with: python3 -m unittest test_inference.py -v
"""

import unittest
from datetime import date, timedelta

import numpy as np
from scipy import stats

import db
import inference


class InferenceTestCase(unittest.TestCase):
    def setUp(self):
        db.DB_PATH = ":memory:"
        self._conn = db.sqlite3.connect(db.DB_PATH)
        self._conn.execute("PRAGMA foreign_keys = ON;")
        self._real_get_connection = db.get_connection
        db.get_connection = lambda: self._conn
        with open(db.SCHEMA_PATH) as f:
            self._conn.executescript(f.read())
        self.exercise_id = db.add_exercise("Bench Press", "Push")

    def tearDown(self):
        db.get_connection = self._real_get_connection
        self._conn.close()

    def _log(self, day_offset, weight, reps):
        workout_date = (date(2026, 1, 1) + timedelta(days=day_offset * 2)).isoformat()
        workout_id = db.add_workout(workout_date)
        db.log_set(workout_id, self.exercise_id, 1, weight, reps)

    # ---- trend_significance ----

    def test_trend_insufficient_sessions_returns_none(self):
        self._log(0, 100, 5)
        self._log(1, 105, 5)
        result = inference.trend_significance("Bench Press")
        self.assertIsNone(result["significant"])

    def test_trend_clear_linear_increase_is_significant(self):
        for i, weight in enumerate([100, 105, 110, 115, 120, 125]):
            self._log(i, weight, 5)
        result = inference.trend_significance("Bench Press")
        self.assertTrue(result["significant"])
        # est_1rm = weight * (1 + reps/30); with reps fixed at 5, a weight step
        # of 5/session scales to an est_1rm step of ~5 * (1 + 5/30) = 5.8333
        # (estimated_1rm() rounds to 1 decimal, so allow a small tolerance).
        self.assertAlmostEqual(result["slope"], 5.8333, delta=0.02)
        self.assertLess(result["p_value"], 0.05)

    def test_trend_noisy_flat_data_is_not_significant(self):
        for i, weight in enumerate([100, 130, 90, 120, 95, 115]):
            self._log(i, weight, 5)
        result = inference.trend_significance("Bench Press")
        self.assertFalse(result["significant"])
        self.assertGreaterEqual(result["p_value"], 0.05)

    # ---- rep_range_comparison ----

    def test_rep_range_insufficient_data_returns_none(self):
        self._log(0, 200, 5)  # only one low-rep set, no high-rep sets
        result = inference.rep_range_comparison("Bench Press")
        self.assertIsNone(result["significant"])

    def test_rep_range_clear_separation_is_significant(self):
        for i, (w, r) in enumerate([(200, 5), (202, 5), (198, 6)]):
            self._log(i, w, r)
        for i, (w, r) in enumerate([(100, 10), (102, 8), (98, 9)], start=10):
            self._log(i, w, r)

        result = inference.rep_range_comparison("Bench Press")
        self.assertTrue(result["significant"])
        self.assertLess(result["p_value"], 0.05)
        self.assertGreater(result["mean_est_1rm_low_rep"], result["mean_est_1rm_high_rep"])

    def test_rep_range_overlapping_data_is_not_significant(self):
        for i, (w, r) in enumerate([(100, 5), (110, 6), (90, 5)]):
            self._log(i, w, r)
        for i, (w, r) in enumerate([(90, 9), (105, 8), (95, 10)], start=10):
            self._log(i, w, r)

        result = inference.rep_range_comparison("Bench Press")
        self.assertFalse(result["significant"])
        self.assertGreaterEqual(result["p_value"], 0.05)


class TrendTestCase(unittest.TestCase):
    """The trend test on simulated lifts, where the right answer is known."""

    LIFTERS, LIFTS, SESSIONS = 40, 15, 14

    def _simulate(self, gain, share=0.3):
        """Lifts that gain `gain` per session, where `share` of the randomness carries over."""
        rng = np.random.default_rng(0)
        size = (self.LIFTERS, self.LIFTS, self.SESSIONS)
        lasting = np.cumsum(rng.normal(size=size), axis=2) * np.sqrt(share)
        one_day = rng.normal(size=size) * np.sqrt(1 - share)
        return 100 + gain * np.arange(self.SESSIONS) + lasting + one_day

    def _flagged(self, lifters):
        """Share of lifts called significant by (ordinary regression, this app)."""
        ordinary = ours = 0
        for lifts in lifters:
            share = inference.carry_over_share(lifts)
            for values in lifts:
                ordinary += stats.linregress(range(len(values)), values).pvalue < 0.05
                ours += inference.trend_test(values, share)["p_value"] < 0.05
        total = self.LIFTERS * self.LIFTS
        return ordinary / total, ours / total

    def test_no_carry_over_matches_ordinary_regression(self):
        """The new error bar only differs because of carry-over. Without any,
        the result must be the textbook one."""
        values = self._simulate(gain=0.5)[0, 0]
        ours = inference.trend_test(values, share=0.0)
        textbook = stats.linregress(range(len(values)), values)
        self.assertAlmostEqual(ours["slope"], textbook.slope)
        self.assertAlmostEqual(ours["p_value"], textbook.pvalue)

    def test_rarely_reports_a_trend_that_is_not_there(self):
        """The original bug: ordinary regression raises far too many false alarms."""
        ordinary, ours = self._flagged(self._simulate(gain=0))
        self.assertGreater(ordinary, 0.25)
        self.assertLessEqual(ours, 0.05)

    def test_still_finds_a_strong_trend(self):
        _, ours = self._flagged(self._simulate(gain=1))
        self.assertGreater(ours, 0.80)

    def test_carry_over_widens_the_range_but_keeps_the_slope(self):
        values = self._simulate(gain=0.5)[0, 0]
        without, with_carry_over = (inference.trend_test(values, share) for share in (0.0, 0.8))
        self.assertAlmostEqual(without["slope"], with_carry_over["slope"])
        self.assertLess(with_carry_over["ci_low"], without["ci_low"])
        self.assertGreater(with_carry_over["ci_high"], without["ci_high"])

    def test_assumes_full_carry_over_when_there_is_no_data(self):
        self.assertEqual(inference.carry_over_share([]), 1.0)
        self.assertEqual(inference.carry_over_share([[100, 105]]), 1.0)

    def test_a_lift_that_never_changes_is_not_a_trend(self):
        """Bodyweight lifts logged at 0 lbs have an estimated 1RM of 0 every session."""
        result = inference.trend_test([0.0] * 6, share=1.0)
        self.assertEqual((result["slope"], result["p_value"]), (0.0, 1.0))


if __name__ == "__main__":
    unittest.main()
