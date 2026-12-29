"""
test_app.py
Runs the real Streamlit app against a temporary database, the way a person
would use it. Never touches workouts.db.

Run with: python3 -m unittest test_app.py -v
"""

import random
import sqlite3
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

import db
import seed_data

APP_PATH = str(Path(__file__).parent / "app.py")


class AppTestCase(unittest.TestCase):
    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self._real_path = db.DB_PATH
        db.DB_PATH = Path(self._folder.name) / "test.db"
        db.init_db()

    def tearDown(self):
        db.DB_PATH = self._real_path
        self._folder.cleanup()

    def _query(self, sql):
        conn = sqlite3.connect(db.DB_PATH)
        try:
            return conn.execute(sql).fetchall()
        finally:
            conn.close()

    def test_log_set_button_builds_one_workout(self):
        """Three clicks on Log Set are three sets of one workout, not three workouts."""
        db.add_exercise("Bench Press", "Push")
        app = AppTest.from_file(APP_PATH, default_timeout=60).run()
        for _ in range(3):
            next(b for b in app.button if b.label == "Log Set").click()
            app.run()
        self.assertFalse(app.exception)
        self.assertEqual(self._query("SELECT COUNT(*) FROM workouts"), [(1,)])
        self.assertEqual(self._query("SELECT set_number FROM sets ORDER BY id"), [(1,), (2,), (3,)])

    def test_every_tab_works_with_training_history(self):
        ids = {name: db.add_exercise(name, group, niche) for name, group, niche in seed_data.ALL_EXERCISES}
        workouts = {}
        history = [s for s in seed_data.generate_sets(random.Random(seed_data.SAMPLE_DATA_SEED))
                   if s[0] < "2026-04-01"]  # one month is enough, and faster
        conn = sqlite3.connect(db.DB_PATH)
        for day, name, set_number, weight, reps in history:
            if day not in workouts:
                workouts[day] = conn.execute("INSERT INTO workouts (workout_date) VALUES (?)", (day,)).lastrowid
            conn.execute("INSERT INTO sets (workout_id, exercise_id, set_number, weight, reps) VALUES (?, ?, ?, ?, ?)",
                         (workouts[day], ids[name], set_number, weight, reps))
        conn.commit()
        conn.close()
        app = AppTest.from_file(APP_PATH, default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.tabs), 6)
        self.assertIn("p-value", [m.label for m in app.metric])


if __name__ == "__main__":
    unittest.main()
