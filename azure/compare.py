"""
compare.py
Checks Azure SQL against SQLite: first every copied row, then the results of the
four queries in queries.py. Only reads. Exits with an error if anything differs.

    python azure/compare.py
"""

import math
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

import db
import queries
from migrate import TABLES, read_sqlite


def normalize(rows) -> list:
    """Dates to ISO text, sorted, so neither type nor tie order matters."""
    clean = [tuple(v.isoformat() if isinstance(v, date) else v for v in row) for row in rows]
    return sorted(clean, key=lambda row: tuple((v is None, str(v)) for v in row[:4]))


def same_value(a, b) -> bool:
    if isinstance(a, float) or isinstance(b, float):
        # Floating-point sums can differ in the last digits depending on row order.
        return a is not None and b is not None and math.isclose(a, b, abs_tol=1e-6)
    return a == b


def matches(left, right) -> bool:
    left, right = normalize(left), normalize(right)
    return len(left) == len(right) and all(
        len(a) == len(b) and all(map(same_value, a, b)) for a, b in zip(left, right)
    )


def compare(conn) -> bool:
    cur = conn.cursor()
    results = []

    def check(label, sqlite_rows, azure_rows):
        ok = matches(sqlite_rows, azure_rows)
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {label} ({len(azure_rows)} rows)")

    for table, rows in read_sqlite().items():
        azure_rows = cur.execute(f"SELECT {', '.join(TABLES[table])} FROM dbo.{table}").fetchall()
        check(f"table {table}", rows, azure_rows)

    check("get_all_sets_with_details", db.get_all_sets_with_details(),
          cur.execute(queries.ALL_SETS_WITH_DETAILS).fetchall())
    check("get_exercise_last_trained", db.get_exercise_last_trained().items(),
          cur.execute(queries.EXERCISE_LAST_TRAINED).fetchall())
    check("get_exercise_avg_session_volume", db.get_exercise_avg_session_volume().items(),
          cur.execute(queries.EXERCISE_AVG_SESSION_VOLUME).fetchall())
    for _id, name, _group, _niche in db.get_all_exercises():
        check(f"get_session_volume_window_stats: {name}",
              db.get_session_volume_window_stats(name)[0],
              cur.execute(queries.SESSION_VOLUME_WINDOW_STATS, name).fetchall())
    return all(results)


if __name__ == "__main__":
    from connection import connect
    connection = connect()
    try:
        passed = compare(connection)
    finally:
        connection.close()
    print("All checks passed." if passed else "Some checks FAILED.")
    sys.exit(0 if passed else 1)
