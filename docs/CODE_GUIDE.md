# Code guide

Last checked against the code: 2026-12-29.

## `schema.sql`
Creates the three tables and one index only if they are missing, so it is safe to run on every start.

## `db.py`: every app query

`get_connection()` opens the file and turns on foreign keys. `with conn:` commits or rolls back; it does not close the connection.

| Function | Database operation |
|---|---|
| `init_db` | Runs `schema.sql` |
| `add_exercise` | `INSERT OR IGNORE`, then looks up the id. A repeated name returns the existing id |
| `add_workout` | Inserts a date and returns the new id |
| `log_set` | Inserts one set into a known workout. Used to load the sample data |
| `log_set_on_date` | What the Log Set button uses. Finds or creates that day's workout, works out the set number and saves the set, all in one transaction |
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
| `best_set_history_by_exercise` | The same series for every exercise, from one query. The trend test needs them all |
| `volume_over_time` | Total `weight * reps` per date |
| `progressive_overload_trend` | Straight-line slope. Above 0.5 is up, below -0.5 is down, otherwise flat. Needs 3 sessions. It describes the data and does not test it |
| `detect_plateau` | True if the last 4 sessions did not beat the earlier best. Needs 5 sessions |
| `muscle_group_balance` | Each muscle group's share of recent volume |
| `personal_records` | The set with the highest estimated 1RM |

## `inference.py`: is a pattern more than noise?

- `trend_significance`: the same slope, with a p-value and 95% range that allow for carry-over. Needs 4 sessions. It uses the next three functions.
- `_fit_randomness`: looks at the change from each session to the next. A change that lasts is carry-over. A change that reverses next time was just a good or bad day. It scores how well one mix of the two fits a lift.
- `carry_over_share`: tries 21 mixes, from no carry-over to all carry-over, on every lift together. It uses the largest share that still fits, because that is the cautious choice.
- `trend_test`: the ordinary regression slope with a corrected error bar. With no carry-over it gives exactly the same answer as `scipy.stats.linregress`.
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

`load_helpers` imports `db`, `analytics`, `recommender` and `inference` in place of normal imports. Streamlit keeps those files in memory between page loads, so after a code update a visitor could get an old copy. It works in three parts:

1. **Lock:** one visitor at a time loads the helpers. `helper_state` keeps the lock where every visitor shares it.
2. **Version check:** it compares when each file was last changed. If any changed, all four reload together.
3. **Retry:** if Streamlit removes a helper while it is being imported, it tries again, up to five times.

## `seed_data.py`: sample data

`generate_sets` produces sessions on Monday, Tuesday, Thursday and Saturday from March to May 2026. `build` saves them. The fixed seed (42) makes the result repeatable.

The weights average -0.1 lbs per session, so the sample data has no real upward trend.

## Tests

28 tests. None of them touch `workouts.db`: they use an in-memory or temporary database.

| File | Tests | What it covers |
|---|---|---|
| `test_inference.py` | 12 | Statistics, including simulated lifts where the right answer is known |
| `test_db.py` | 6 | Logging sets, the all-or-nothing transaction, several people logging at once, and the index |
| `test_recommender.py` | 5 | The recommender |
| `test_app.py` | 4 | The real app: clicking Log Set three times, loading every tab, and two kinds of code update |
| `test_seed_data.py` | 1 | The sample data stays the same |

`test_requeue_prefers_least_recently_trained_within_same_group` checks for no duplicates and that Pull appears. It does not check the order its name describes.

## `validation/`: checking the claims

| File | What it measures (run 2026-12-29) |
|---|---|
| `trend_false_alarms.py` | With no real trend, ordinary regression reports one 39.3% of the time and this app 1.2%. As carry-over rises from 0% to 100%, this app stays between 0.4% and 5.0% |
| `query_speed.py` | At 1,000,000 generated sets the slowest query drops from 842 ms to 212 ms. All four are 2.0 to 4.0 times faster with the same results. The database grows from 27 MB to 51 MB |

Times depend on the computer, so expect different milliseconds and similar ratios.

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
