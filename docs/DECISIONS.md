# Decisions, problems and fixes

Newest first. "Reason" comes from the code, commit messages or a recorded discussion.

## 2026-12-29: Keep helper files in step with app.py

**Load the helpers through `load_helpers` instead of normal imports.**
Problem: the live demo showed a KeyError after a code update. Streamlit keeps helper files in memory, and that can go wrong in two ways:

| When the update arrives | What happens | Does a refresh fix it? |
|---|---|---|
| Nobody has the page open | The new `app.py` runs with old helpers: `KeyError: 'direction'` | No, only a reboot |
| Pages are open | Streamlit removes a helper while a page is importing it: `KeyError: 'db'` | Yes |

The second is a known Streamlit bug ([issue 6404](https://github.com/streamlit/streamlit/issues/6404)).
Fix: a lock, a check of when each file last changed, and a retry.

Simulated on a Mac with the live demo's package versions:

| Test | Old code | With the fix |
|---|---|---|
| Update with nobody watching | KeyError on every visit (2 updates) | None (6 updates) |
| Update with 6 pages open | 12 KeyErrors (3 updates) | None (5 updates) |

Alternative: upgrading Streamlit from 1.50.0 to 1.69.0. The error with nobody watching was still there. Streamlit merged its own fix for the other one on 2026-12-21, but the 1.69.0 source does not include it.
Trade-off: about 30 more lines in `app.py` to work around Streamlit. Once a release includes its fix, the retry may not be needed. The version check still would be.
Not the cause: waking from sleep. Freshly started servers gave no errors without a code update.

## 2026-12-29: Fixes from testing the project like an interviewer

**Correct the trend test's error bar.**
Problem: the app and README called the Bench Press trend significant, but the sample data has no real trend. On simulated lifts with no trend, the test gave a false alarm 39% of the time. It should be about 5%.
Cause: ordinary regression assumes sessions are independent. Strength carries over from one to the next.
Fix: keep the same slope and widen its error bar for carry-over, estimated from all lifts together.
Trade-off: it misses more real gains. It finds 56% of real gains of 3 lbs per session.

Options compared by simulation:

| Option | Result |
|---|---|
| Average over every possible amount of carry-over, one lift at a time | False alarms reached 15% when carry-over was strong |
| Use the single best-fitting amount, one lift at a time | False alarms reached 21% |
| Use all lifts together and a new slope estimate | Valid, and finds about 3 points more real gains, but the slope no longer matches the Analytics tab |
| **Use all lifts together and keep the ordinary slope** | Chosen. Valid, and the simplest to explain |

**One workout per date.**
Problem: each Log Set click created a new workout and saved it as set 1.
Fix: find or create the day's workout and save the set in one transaction, so a failure leaves nothing half-saved. The transaction locks the database before reading. Without that lock, 8 simulated people logging at once broke the numbering in 15 of 15 trials; with it, 0 of 15.
Trade-off: two sessions on the same day are combined.

**Add a covering index on `sets`.**
Reason: the analytics queries were scanning the whole table. At 1,000,000 generated sets the slowest dropped from 842 ms to 212 ms.
Alternative: an index on only `exercise_id, workout_id` was smaller (41 MB against 51 MB), but average volume took twice as long.
Trade-off: the database is larger, and every new set also updates the index.

**Give every chart its own key.**
Problem: logging a new exercise at 0 lbs made two charts identical, and Streamlit stopped with a duplicate ID error. The new app test found this.

**Use one generator for the sample data and the simulations.**
Reason: checking the trend test against a copy of the generator could drift from the real one. The sample data is unchanged.

## 2026-12-28: Azure SQL and Power BI

**Use a personal Azure account.**
Problem: the student subscription was created in the university's directory, which blocks Azure portal access. The subscription was invisible from the personal account.
How it was found: the directory ID that owns the subscription matched the university's directory ID.
Fix: a separate Azure free account.

**Host in West US 3.**
Problem: Azure did not allow this new subscription to create a server in West US 2.

**Use the free database tier with overage billing disabled.**
Trade-off: the database pauses until the next month if the free limit is reached.

**Allow Azure services through the firewall.**
Reason: Power BI needs to connect.
Trade-off: other Azure customers' services can also reach the login, so the password matters.

**Keep SQLite as the app's database.** Azure is a separate copy for reporting.
Reason: the app must keep working without a cloud account.
Trade-off: Azure does not update itself when new sets are logged.

**Use `pyodbc`, not `mssql-python`.**
Problem: the newer Microsoft driver's Mac builds target macOS 15, and this Mac runs 14.6.
Trade-off: `pyodbc` needs a separate ODBC driver installed.

**Keep the original ids.** `IDENTITY_INSERT` lets the script supply them.
Reason: `sets` refers to those ids, so new ones could link sets to the wrong rows.

**Copy in one transaction and refuse non-empty tables.**
Reason: a failed run leaves no partial data, and a repeated run cannot duplicate rows.

**Use `FLOAT` for weight.**
Reason: it matches SQLite's `REAL`, so results can be compared directly.
Alternative: `DECIMAL`, which stores decimals exactly and suits money or strict rounding.

**Compare results, not just row counts.**
Reason: equal counts can hide changed values.

**Give Power BI two views.**
Reason: the joins and window functions stay in SQL, where they can be tested.

**Use Import mode in Power BI, not DirectQuery.** Import stores a copy of the data; DirectQuery asks the database on each interaction.
Reason: the data is small, the free database is not used on every click, and the report keeps its last data if the database pauses or is removed.
Trade-off: it needs a refresh to show new data.

**Build the report from one view.** All three visuals and the exercise filter use `vw_set_details`.
Reason: one table needs no relationships, so the filter reaches everything. `vw_session_volume` is loaded but not used on the page yet.

**Keep secrets in `.env`.** Only the blank `.env.example` is tracked.
Limit: the scripts use one login. A production setup would give Power BI a separate read-only account.

**Compare with GitHub before starting work.**
Problem: this branch began from an old local `main`, so its README conflicted with newer edits on GitHub.
Fix: merge the newer `main`, keep its README, and add only the Azure and Power BI parts.
Lesson: run `git fetch` and compare with `origin/main` before creating a branch.

**AI assistance.** Claude wrote the Azure scripts and these documents at the project owner's direction.

## 2026-09-21: Pin Streamlit to 1.50.0 (commit `a25c6f5`)

Problem: tab styling worked locally but broke when deployed, because the deployed app installed a newer Streamlit with different HTML.
Fix: pin the tested version and target Streamlit's `data-testid` attribute.
Lesson: unpinned dependencies can make two environments behave differently. pandas, NumPy, Plotly and SciPy are still unpinned.

## 2026-09-21: Window functions and hypothesis tests (commit `ebe8882`)

Session change, rolling average and rank are calculated in SQL. The statistics add uncertainty to a trend that was previously only a slope. The rep-range test is labelled observational because reps were not randomly assigned.

## 2026-09-21: Greedy recommender (commit `e907b05`)

Always address the largest muscle-group deficit first.
Trade-off, stated in the code: it is simple and explainable, but does not guarantee the best overall plan.
