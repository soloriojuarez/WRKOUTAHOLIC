"""
db.py
Database access layer. Wraps raw SQL against a local SQLite file so the
rest of the app never writes ad-hoc queries. Demonstrates: table creation,
parameterized inserts, and multi-table JOINs.
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "workouts.db"
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Create tables if they don't exist yet."""
    with get_connection() as conn:
        with open(SCHEMA_PATH) as f:
            conn.executescript(f.read())


def add_exercise(name: str, muscle_group: str, is_niche: bool = False) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO exercises (name, muscle_group, is_niche) VALUES (?, ?, ?)",
            (name, muscle_group, int(is_niche)),
        )
        conn.commit()
        row = conn.execute("SELECT id FROM exercises WHERE name = ?", (name,)).fetchone()
        return row[0]


def add_workout(workout_date: str) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO workouts (workout_date) VALUES (?)", (workout_date,)
        )
        conn.commit()
        return cur.lastrowid


def log_set(workout_id: int, exercise_id: int, set_number: int, weight: float, reps: int):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO sets (workout_id, exercise_id, set_number, weight, reps)
               VALUES (?, ?, ?, ?, ?)""",
            (workout_id, exercise_id, set_number, weight, reps),
        )
        conn.commit()


def log_set_on_date(workout_date: str, exercise_id: int, weight: float, reps: int) -> int:
    """
    Adds a set to that day's workout and returns its set number (1, 2, 3...).
    The first set of the day creates the workout.

    It is all one transaction, so a failed set can't leave an empty workout
    behind. BEGIN IMMEDIATE takes the write lock before reading, so two people
    logging at the same moment can't both create the day's workout.
    """
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        workout_id = conn.execute(
            "SELECT MIN(id) FROM workouts WHERE workout_date = ?", (workout_date,)
        ).fetchone()[0]
        if workout_id is None:
            workout_id = conn.execute(
                "INSERT INTO workouts (workout_date) VALUES (?)", (workout_date,)
            ).lastrowid
        set_number = conn.execute(
            """SELECT COALESCE(MAX(set_number), 0) + 1 FROM sets
               WHERE workout_id = ? AND exercise_id = ?""",
            (workout_id, exercise_id),
        ).fetchone()[0]
        conn.execute(
            """INSERT INTO sets (workout_id, exercise_id, set_number, weight, reps)
               VALUES (?, ?, ?, ?, ?)""",
            (workout_id, exercise_id, set_number, weight, reps),
        )
        return set_number


def get_all_exercises():
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, muscle_group, is_niche FROM exercises ORDER BY name"
        ).fetchall()


def get_sets_for_exercise(exercise_name: str):
    """JOIN sets -> workouts -> exercises to get a full history for one lift."""
    query = """
        SELECT w.workout_date, s.set_number, s.weight, s.reps
        FROM sets s
        JOIN workouts w ON s.workout_id = w.id
        JOIN exercises e ON s.exercise_id = e.id
        WHERE e.name = ?
        ORDER BY w.workout_date, s.set_number
    """
    with get_connection() as conn:
        return conn.execute(query, (exercise_name,)).fetchall()


def get_all_sets_with_details():
    """Full JOIN across all three tables - the base dataset analytics.py works from."""
    query = """
        SELECT w.workout_date, e.name AS exercise, e.muscle_group,
               s.set_number, s.weight, s.reps
        FROM sets s
        JOIN workouts w ON s.workout_id = w.id
        JOIN exercises e ON s.exercise_id = e.id
        ORDER BY w.workout_date
    """
    with get_connection() as conn:
        return conn.execute(query).fetchall()


def get_exercise_last_trained() -> dict:
    """Map of exercise name -> most recent workout_date it was logged on
    (missing/None if never trained). Feeds the recommender's recency scoring."""
    query = """
        SELECT e.name, MAX(w.workout_date) AS last_trained
        FROM exercises e
        LEFT JOIN sets s ON s.exercise_id = e.id
        LEFT JOIN workouts w ON s.workout_id = w.id
        GROUP BY e.id
    """
    with get_connection() as conn:
        rows = conn.execute(query).fetchall()
    return {name: last for name, last in rows}


def get_session_volume_window_stats(exercise_name: str):
    """
    Per-session volume for one exercise, annotated entirely in SQL via window
    functions: LAG() for session-over-session % change, a 3-session moving
    average via an explicit frame (ROWS BETWEEN), and RANK() to surface best
    sessions - the CTE + window-function idioms behind cohort/retention-style
    analytics queries, done natively instead of in pandas.
    """
    query = """
        WITH session_volume AS (
            SELECT w.workout_date AS workout_date, SUM(s.weight * s.reps) AS volume
            FROM sets s
            JOIN workouts w ON s.workout_id = w.id
            JOIN exercises e ON s.exercise_id = e.id
            WHERE e.name = ?
            GROUP BY w.workout_date
        )
        SELECT
            workout_date,
            volume,
            ROUND(
                (volume - LAG(volume) OVER (ORDER BY workout_date)) * 100.0
                / NULLIF(LAG(volume) OVER (ORDER BY workout_date), 0), 1
            ) AS pct_change_vs_prev_session,
            ROUND(AVG(volume) OVER (
                ORDER BY workout_date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
            ), 1) AS rolling_3session_avg_volume,
            RANK() OVER (ORDER BY volume DESC) AS volume_rank
        FROM session_volume
        ORDER BY workout_date
    """
    with get_connection() as conn:
        rows = conn.execute(query, (exercise_name,)).fetchall()
    columns = ["workout_date", "volume", "pct_change_vs_prev_session",
               "rolling_3session_avg_volume", "volume_rank"]
    return rows, columns


def get_sets_by_rep_range(exercise_name: str):
    """Every individual set for one exercise (weight, reps) - the raw rows
    the rep-range hypothesis test groups and compares."""
    query = """
        SELECT s.weight, s.reps
        FROM sets s
        JOIN exercises e ON s.exercise_id = e.id
        WHERE e.name = ?
    """
    with get_connection() as conn:
        return conn.execute(query, (exercise_name,)).fetchall()


def get_exercise_avg_session_volume() -> dict:
    """Map of exercise name -> average total volume (weight x reps, summed
    per session) across sessions it has appeared in. Used by the recommender
    to estimate how much one more session of an exercise would help close a
    muscle-group deficit; exercises with no history simply won't have a key."""
    query = """
        SELECT e.name, AVG(sv.session_volume) AS avg_volume
        FROM exercises e
        JOIN (
            SELECT s.exercise_id, s.workout_id, SUM(s.weight * s.reps) AS session_volume
            FROM sets s
            GROUP BY s.exercise_id, s.workout_id
        ) sv ON sv.exercise_id = e.id
        GROUP BY e.id
    """
    with get_connection() as conn:
        rows = conn.execute(query).fetchall()
    return {name: vol for name, vol in rows}
