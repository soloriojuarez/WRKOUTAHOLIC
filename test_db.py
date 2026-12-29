"""
test_db.py
Unit tests for logging sets and for the analytics index, against an in-memory
or temporary SQLite DB. Never touches workouts.db.

Run with: python3 -m unittest test_db.py -v
"""

import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import db


class LoggingTestCase(unittest.TestCase):
    def setUp(self):
        self._conn = sqlite3.connect(":memory:")
        self._conn.execute("PRAGMA foreign_keys = ON;")
        self._real_get_connection = db.get_connection
        db.get_connection = lambda: self._conn
        with open(db.SCHEMA_PATH) as f:
            self._conn.executescript(f.read())
        self.bench = db.add_exercise("Bench Press", "Push")
        self.squat = db.add_exercise("Squat", "Legs")

    def tearDown(self):
        db.get_connection = self._real_get_connection
        self._conn.close()

    def _count(self, table):
        return self._conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def test_sets_on_one_day_share_a_workout(self):
        """The original bug: every logged set became its own workout, as set 1."""
        numbers = [db.log_set_on_date("2026-06-01", self.bench, 135, 8) for _ in range(3)]
        self.assertEqual(numbers, [1, 2, 3])
        self.assertEqual(self._count("workouts"), 1)
        # Volume per workout now covers all three sets, not one: 3 x 135 x 8.
        self.assertEqual(db.get_exercise_avg_session_volume(), {"Bench Press": 3240.0})

    def test_set_numbers_restart_for_each_exercise(self):
        db.log_set_on_date("2026-06-01", self.bench, 135, 8)
        db.log_set_on_date("2026-06-01", self.bench, 135, 8)
        self.assertEqual(db.log_set_on_date("2026-06-01", self.squat, 185, 5), 1)
        self.assertEqual(self._count("workouts"), 1)

    def test_a_new_day_starts_a_new_workout(self):
        db.log_set_on_date("2026-06-01", self.bench, 135, 8)
        self.assertEqual(db.log_set_on_date("2026-06-03", self.bench, 140, 8), 1)
        self.assertEqual(self._count("workouts"), 2)

    def test_a_failed_set_leaves_no_empty_workout(self):
        """The workout and the set are one transaction: both are saved or neither."""
        with self.assertRaises(sqlite3.IntegrityError):
            db.log_set_on_date("2026-06-01", 999, 135, 8)  # no such exercise
        self.assertEqual(self._count("workouts"), 0)
        self.assertEqual(self._count("sets"), 0)

    def test_exercise_lookups_are_answered_by_the_index(self):
        plan = self._conn.execute(
            """EXPLAIN QUERY PLAN SELECT workout_id, SUM(weight * reps) FROM sets
               WHERE exercise_id = ? GROUP BY workout_id""", (self.bench,)
        ).fetchall()
        self.assertIn("COVERING INDEX idx_sets_exercise_workout", plan[0][3])


class SimultaneousLoggingTestCase(unittest.TestCase):
    """Needs a real file: each person's click opens its own connection."""

    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self._real_path = db.DB_PATH
        db.DB_PATH = Path(self._folder.name) / "test.db"
        db.init_db()

    def tearDown(self):
        db.DB_PATH = self._real_path
        self._folder.cleanup()

    def test_people_logging_at_once_share_one_workout(self):
        bench = db.add_exercise("Bench Press", "Push")
        with ThreadPoolExecutor(max_workers=8) as people:
            numbers = list(people.map(lambda _: db.log_set_on_date("2026-06-01", bench, 135, 8), range(40)))
        self.assertEqual(sorted(numbers), list(range(1, 41)))
        conn = sqlite3.connect(db.DB_PATH)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM workouts").fetchone()[0], 1)
        conn.close()


if __name__ == "__main__":
    unittest.main()
