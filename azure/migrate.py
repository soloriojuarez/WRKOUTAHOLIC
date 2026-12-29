"""
migrate.py
Copies workouts.db into Azure SQL, keeping the same ids. SQLite is opened
read-only.

    python azure/migrate.py          preview: reads SQLite, never contacts Azure
    python azure/migrate.py --run    creates tables, copies rows, creates views

The copy is one transaction: if anything fails, no rows are kept. It refuses to
run if the Azure tables already hold data, so it cannot create duplicates.
"""

import argparse
import sqlite3
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
SQLITE_PATH = HERE.parent / "workouts.db"

# Parents before children, so every foreign key already has its target row.
TABLES = {
    "exercises": ["id", "name", "muscle_group", "is_niche"],
    "workouts": ["id", "workout_date"],
    "sets": ["id", "workout_id", "exercise_id", "set_number", "weight", "reps"],
}


def read_sqlite() -> dict:
    conn = sqlite3.connect(f"{SQLITE_PATH.as_uri()}?mode=ro", uri=True)
    try:
        data = {
            table: conn.execute(f"SELECT {', '.join(cols)} FROM {table} ORDER BY id").fetchall()
            for table, cols in TABLES.items()
        }
    finally:
        conn.close()
    # Text dates become real dates; an invalid one raises here, before Azure is touched.
    data["workouts"] = [(id_, date.fromisoformat(day)) for id_, day in data["workouts"]]
    return data


def copy_to_azure(conn, data: dict):
    cur = conn.cursor()
    cur.execute((HERE / "schema.sql").read_text())
    for table in TABLES:
        if cur.execute(f"SELECT COUNT(*) FROM dbo.{table}").fetchone()[0]:
            raise SystemExit(f"dbo.{table} already has rows. Nothing was copied.")

    for table, cols in TABLES.items():
        marks = ", ".join("?" for _ in cols)
        # Azure normally generates ids. IDENTITY_INSERT lets us supply the originals.
        cur.execute(f"SET IDENTITY_INSERT dbo.{table} ON")
        cur.executemany(
            f"INSERT INTO dbo.{table} ({', '.join(cols)}) VALUES ({marks})", data[table]
        )
        cur.execute(f"SET IDENTITY_INSERT dbo.{table} OFF")
        copied = cur.execute(f"SELECT COUNT(*) FROM dbo.{table}").fetchone()[0]
        if copied != len(data[table]):
            raise RuntimeError(f"{table}: expected {len(data[table])} rows, found {copied}")
        print(f"  {table}: {copied} rows")

    for batch in (HERE / "views.sql").read_text().split("\nGO\n"):
        if batch.strip():
            cur.execute(batch)


def main():
    parser = argparse.ArgumentParser(description="Copy workouts.db into Azure SQL.")
    parser.add_argument("--run", action="store_true", help="actually copy the data")
    args = parser.parse_args()

    data = read_sqlite()
    print("Read from SQLite:")
    for table, rows in data.items():
        print(f"  {table}: {len(rows)} rows")
    if not args.run:
        print("Preview only. Azure was not contacted. Add --run to copy.")
        return

    from connection import connect  # imported here so the preview needs no driver
    conn = connect()
    try:
        print("Copying to Azure SQL:")
        copy_to_azure(conn, data)
        conn.commit()
        print("Done. Next: python azure/compare.py")
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
