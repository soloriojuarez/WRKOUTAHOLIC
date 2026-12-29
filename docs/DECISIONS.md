# Decisions, problems and fixes

Newest first. "Reason" comes from the code, commit messages or a recorded discussion.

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
