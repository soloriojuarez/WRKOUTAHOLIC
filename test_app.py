"""
test_app.py
Runs the real Streamlit app against a temporary database, the way a person
would use it. Never touches workouts.db.

Run with: python3 -m unittest test_app.py -v
"""

import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

import db
import seed_data

PROJECT = Path(__file__).parent
APP_PATH = str(PROJECT / "app.py")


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


class CodeUpdateTestCase(unittest.TestCase):
    """
    What visitors see when new code reaches a server that is already running.

    Each test runs in its own Python process on a copy of the project, because
    it changes helper files and reloads them.
    """

    def setUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.copy = Path(self._folder.name)
        for file in [*PROJECT.glob("*.py"), PROJECT / "schema.sql", PROJECT / "workouts.db"]:
            shutil.copy(file, self.copy)

    def tearDown(self):
        self._folder.cleanup()

    def _run(self, steps: str) -> str:
        """Runs steps in a new process. visit() loads the page and returns its text."""
        script = """
            from pathlib import Path
            from streamlit.testing.v1 import AppTest

            def visit():
                app = AppTest.from_file("app.py", default_timeout=60).run()
                return " ".join([e.message for e in app.exception] + [m.value for m in app.markdown])
        """
        result = subprocess.run([sys.executable, "-c", textwrap.dedent(script) + textwrap.dedent(steps)],
                                cwd=self.copy, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        return result.stdout

    def test_next_visitor_gets_the_updated_helpers(self):
        """Streamlit reads app.py again after an update, but used to keep old helpers in memory."""
        output = self._run("""
            print("before:", "Trending down" in visit())
            helper = Path("analytics.py")
            helper.write_text(helper.read_text().replace("Trending down", "Updated wording"))
            print("after:", "Updated wording" in visit())
        """)
        self.assertIn("before: True", output)
        self.assertIn("after: True", output)

    def test_page_survives_a_helper_removed_while_it_is_importing(self):
        """Streamlit's file watcher can delete a helper mid-import, which raises KeyError."""
        with open(self.copy / "recommender.py", "a") as f:
            f.write(textwrap.dedent("""
                import sys
                from pathlib import Path
                _once = Path(__file__).with_name("removed_once")
                if not _once.exists():
                    _once.touch()
                    del sys.modules[__name__]  # exactly what the watcher does
            """))
        output = self._run("""
            text = visit()
            print("page loaded:", "Recommended exercises" in text, "| shows recommender error:", "'recommender'" in text)
        """)
        self.assertIn("page loaded: True | shows recommender error: False", output)


if __name__ == "__main__":
    unittest.main()
