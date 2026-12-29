# Code guide

Last checked against the code: 2026-12-28.

## `schema.sql`
Creates the three tables only if they are missing, so it is safe to run on every start.

## `db.py`: every app query

`get_connection()` opens the file and turns on foreign keys. `with conn:` commits or rolls back; it does not close the connection.

| Function | Database operation |
|---|---|
| `init_db` | Runs `schema.sql` |
| `add_exercise` | `INSERT OR IGNORE`, then looks up the id. A repeated name returns the existing id |
| `add_workout` | Inserts a date and returns the new id |
| `log_set` | Inserts one set |
| `get_all_exercises` | Reads the catalog by name |
| `get_sets_for_exercise` | Joins three tables for one exercise |
| `get_all_sets_with_details` | Joins three tables for every set |
| `get_exercise_last_trained` | `LEFT JOIN` and `MAX(date)`. `LEFT` keeps exercises with no sets |
| `get_session_volume_window_stats` | CTE totals volume per date, then `LAG`, a 3-session average and `RANK` |
| `get_sets_by_rep_range` | Weight and reps for one exercise. Python does the grouping |
| `get_exercise_avg_session_volume` | Subquery totals each workout, then `AVG` per exercise |

Values are passed separately with `?` placeholders. The database treats them as data, which prevents SQL injection.

## `analytics.py`: descriptive measures

| Function | What it does |
|---|---|
| `estimated_1rm` | Epley formula: `weight * (1 + reps / 30)`, rounded to 1 decimal |
| `exercise_history_df` | One exercise's sets as a DataFrame with estimated 1RM |
| `best_set_over_time` | Highest estimated 1RM per date |
| `volume_over_time` | Total `weight * reps` per date |
| `progressive_overload_trend` | Straight-line slope. Above 0.5 is up, below -0.5 is down, otherwise flat. Needs 3 sessions |
| `detect_plateau` | True if the last 4 sessions did not beat the earlier best. Needs 5 sessions |
| `muscle_group_balance` | Each muscle group's share of recent volume |
| `personal_records` | The set with the highest estimated 1RM |

## `inference.py`: is a pattern more than noise?

- `trend_significance`: regression slope, p-value, R² and 95% confidence interval. Needs 4 sessions.
- `rep_range_comparison`: Welch's t-test of estimated 1RM for sets of 6 or fewer reps against 8 or more. It is observational, so it cannot show cause.

## `recommender.py`: next workout

- `muscle_group_deficits`: target share minus actual share. The target is 100 divided by the number of muscle groups.
- `recommend_next_workout`:
  1. Put each group's deficit in a heap. Values are negative because `heapq` returns the smallest first.
  2. Take the group with the largest deficit.
  3. Choose its longest-untrained exercise. Niche lifts get a 14-day bonus.
  4. Reduce the deficit and put the group back if a gap and unused exercises remain.

The heap work for choosing `k` exercises from `g` groups is about O(k log g). The full function also runs queries and scans each group's exercises.

## `app.py`: screens

Six tabs: Log Workout, History, Exercises, Analytics, Next Workout, Stats Lab. It creates missing tables on start.

## `seed_data.py`: sample data

Generates sessions on Monday, Tuesday, Thursday and Saturday from March to May 2026. `random.seed(42)` makes the result repeatable.

## Tests

11 tests in `test_recommender.py` (5) and `test_inference.py` (6). They replace the database connection with one shared in-memory database, so `workouts.db` is never touched.

`test_requeue_prefers_least_recently_trained_within_same_group` checks for no duplicates and that Pull appears. It does not check the order its name describes.

## `azure/`: cloud copy

| File | Purpose |
|---|---|
| `schema.sql` | The same tables with Azure SQL types |
| `connection.py` | Reads `.env`, connects with encryption, retries while a paused database wakes |
| `migrate.py` | Previews by default. `--run` copies all rows in one transaction and creates the views |
| `queries.py` | Four queries rewritten for Azure SQL |
| `compare.py` | Compares every row and all four query results with SQLite |
| `views.sql` | `vw_set_details` and `vw_session_volume`, for Power BI |

Verified 2026-12-28 on Azure SQL Database:

- 16 exercises, 52 workouts and 729 sets copied, and every row matches SQLite.
- All four queries return the same results as SQLite, with the window query checked for all 16 exercises.
- `vw_session_volume` (208 rows) matches the SQLite window query for every exercise. `vw_set_details` totals 286,740.5 lbs.
- A second `--run` was refused and copied nothing.
- `compare.py` was also tested on a local stand-in with one weight changed, and it failed as it should.

Two of the original SQLite queries run on Azure SQL unchanged: `get_all_sets_with_details` and `get_session_volume_window_stats`. The other two, `get_exercise_last_trained` and `get_exercise_avg_session_volume`, fail with error 8120 until `e.name` is added to `GROUP BY`.
