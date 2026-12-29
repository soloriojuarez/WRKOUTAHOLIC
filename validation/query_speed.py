"""
query_speed.py
Times the app's analytics queries on a large generated database, with and
without the index in schema.sql, and checks both give the same results.

    python validation/query_speed.py                   # 1,000,000 sets
    python validation/query_speed.py --rows 100000

It uses a temporary database and never opens workouts.db.
"""

import argparse
import math
import random
import sqlite3
import statistics
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import db
import seed_data

LIFT = "Squat"
QUERIES = {
    "Last trained, every exercise": lambda: sorted(db.get_exercise_last_trained().items()),
    "Average volume, every exercise": lambda: sorted(db.get_exercise_avg_session_volume().items()),
    "Window functions, one exercise": lambda: db.get_session_volume_window_stats(LIFT)[0],
    "All sets, one exercise": lambda: sorted(db.get_sets_by_rep_range(LIFT)),
}


def load(conn, target: int):
    """Same shape as the sample data: 4 exercises a workout, 3-4 sets of each."""
    rng = random.Random(0)
    conn.executemany("INSERT INTO exercises (name, muscle_group, is_niche) VALUES (?, ?, ?)",
                     seed_data.ALL_EXERCISES)
    exercise_ids = range(1, len(seed_data.ALL_EXERCISES) + 1)
    workouts, sets = [], []
    while len(sets) < target:
        day = date(2023, 1, 1) + timedelta(days=rng.randrange(3 * 365))
        workouts.append((day.isoformat(),))
        for exercise_id in rng.sample(exercise_ids, 4):
            for set_number in range(1, rng.choice([3, 4]) + 1):
                sets.append((len(workouts), exercise_id, set_number,
                             round(rng.uniform(20, 200), 1), rng.choice([5, 6, 8, 8, 10])))
    conn.executemany("INSERT INTO workouts (workout_date) VALUES (?)", workouts)
    conn.executemany("""INSERT INTO sets (workout_id, exercise_id, set_number, weight, reps)
                        VALUES (?, ?, ?, ?, ?)""", sets[:target])
    conn.commit()


def measure() -> dict:
    """Median of 5 runs in milliseconds, and the rows each query returned."""
    results = {}
    for name, query in QUERIES.items():
        times = []
        for _ in range(5):
            start = time.perf_counter()
            rows = query()
            times.append((time.perf_counter() - start) * 1000)
        results[name] = (statistics.median(times), rows)
    return results


def same(left, right) -> bool:
    """Equal rows, allowing for last-digit differences in floating-point sums."""
    return len(left) == len(right) and all(
        math.isclose(a, b, rel_tol=1e-9) if isinstance(a, float) and isinstance(b, float) else a == b
        for row_a, row_b in zip(left, right) for a, b in zip(row_a, row_b)
    )


def main():
    parser = argparse.ArgumentParser(description="Time the analytics queries with and without the index.")
    parser.add_argument("--rows", type=int, default=1_000_000, help="number of sets to generate")
    rows = parser.parse_args().rows

    with tempfile.TemporaryDirectory() as folder:
        db.DB_PATH = Path(folder) / "benchmark.db"
        db.init_db()
        conn = sqlite3.connect(db.DB_PATH)
        conn.execute("DROP INDEX idx_sets_exercise_workout")
        load(conn, rows)
        before, size_before = measure(), db.DB_PATH.stat().st_size
        db.init_db()  # schema.sql puts the index back
        after, size_after = measure(), db.DB_PATH.stat().st_size
        conn.close()

    print(f"{rows:,} sets")
    print(f"{'':32}{'no index':>10}{'index':>10}{'faster':>9}  same results")
    for name in QUERIES:
        old, new = before[name][0], after[name][0]
        print(f"{name:32}{old:>7.0f} ms{new:>7.0f} ms{old / new:>8.1f}x  {same(before[name][1], after[name][1])}")
    print(f"Database size: {size_before / 1e6:.0f} MB without the index, {size_after / 1e6:.0f} MB with it")


if __name__ == "__main__":
    main()
