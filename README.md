# WRKOUTAHOLIC

**No paywalls. Just p-values.** A workout tracker where the analytics are the point:
every chart is computed live from a SQL database, and every trend claim comes with a
p-value. Built as a portfolio project to demonstrate applied data analysis: SQL schema
design, Python/Pandas data processing, statistical inference, and dashboard delivery.

**[▶ Try the live demo](https://wrkoutaholic.streamlit.app)**. It's on free hosting, so if
you see a "Zzzz" page, click *Yes, get this app back up!* and give it about 30 seconds.

![Analytics tab: estimated 1RM trend, training volume, and automatic insights for Bench Press](docs/analytics.png)

## Highlights

- **SQL:** 3-table relational schema with foreign keys; `LAG`, `RANK`, and a 3-session
  moving average (`ROWS BETWEEN`) computed natively in SQLite, not pandas
- **Cloud and BI:** data migrated to Azure SQL Database, checked row by row against SQLite,
  and reported in Power BI
- **Statistics:** a trend test that allows for strength carrying over between sessions.
  Simulation showed an ordinary regression gave false alarms 39% of the time; this one
  gives about 1%. Plus a Welch's t-test across rep ranges, labeled as observational
- **Performance:** a covering index makes the analytics queries 2-4x faster on 1,000,000
  generated sets, with identical results
- **Algorithm:** a greedy priority-queue (`heapq`) recommender that schedules the most
  under-trained muscle group first
- **Documentation:** a metrics dictionary giving the definition and limitations of every
  derived number
- **Tested:** 28 tests, including one that clicks through the running app

## Results on the sample data

The demo ships with 3 months of generated training data (52 sessions, 729 sets,
16 exercises). The generator has no real upward trend built in, so a trustworthy trend
test should stay quiet.

**The first version of this app didn't.** It used an ordinary regression and called 6 of
15 lifts significant, including Bench Press (+1.92 lbs per session, p = 0.014).

The problem was an assumption. A regression p-value treats every session as independent,
but strength carries over from one session to the next, so a lift that is only wandering
can look like steady progress. Simulated lifters, where the right answer is known, show
how much that matters:

| Simulated lifts | Ordinary regression says "trend" | This app says "trend" |
|---|---|---|
| No real trend (false alarms) | 39% | 1% |
| Real gain of 3 lbs per session | 96% | 56% |
| Real gain of 4 lbs per session | 99% | 78% |

That 1% is for lifters like the sample data. Across weaker and stronger carry-over, the
app's false alarms stayed between 0.4% and 5.0%.

The app now flags 0 of 15 lifts. Bench Press keeps its +1.92 slope, but the honest 95%
range is -2.08 to +5.91. The trade-off is that a stricter test misses more real gains, so
a lift needs a bigger change or more sessions to count.

![Stats Lab: slope, p-value, and 95% range for the Bench Press trend, reported as not statistically significant](docs/stats-lab.png)

## Why this project

Most workout trackers log sets and lock analytics behind a paid tier. This project does
the opposite: analytics and insights are the point, computed live from a relational
database.

## Tech stack

| Layer | Tool | Purpose |
|---|---|---|
| Database | SQLite | Relational schema: `exercises`, `workouts`, `sets` with foreign keys |
| Data access | Python (`sqlite3`) | Parameterized queries, multi-table JOINs |
| Analysis | Pandas / NumPy | Aggregation, estimated 1RM (Epley formula), linear regression trend detection |
| Statistical inference | SciPy | Trend test with carry-over between sessions, Welch's t-test, confidence intervals |
| Dashboard | Streamlit | Interactive web UI, no separate frontend framework needed |
| Charts | Plotly | Interactive line/bar charts |
| Cloud copy | Azure SQL Database, `pyodbc` | Migrated copy of the data for reporting |
| Reporting | Power BI | One-page report built from Azure SQL views |
| Testing | `unittest` | 28 tests: the running app, set logging, statistics, recommender, sample data |

## Features

- **Log workouts** against a real exercise catalog; sets logged on the same day form one workout
- **History view** via a full SQL JOIN across all three tables
- **Analytics tab**, including:
  - Estimated 1-rep-max trend per exercise (Epley formula)
  - Total training volume per session
  - Automatic **plateau detection** (no PR in last N sessions)
  - **Progressive overload trend** via NumPy linear regression, with a note on whether it could be chance
  - **Muscle group volume balance** over the trailing 30 days, to flag training imbalances
- **Next Workout** tab: a greedy priority-queue algorithm (`heapq`) recommends the next
  session's exercises by always correcting the most under-trained muscle group first
- **Stats Lab** tab:
  - SQL window functions (`LAG`, `RANK`, moving average via `ROWS BETWEEN`) computed
    natively in SQLite, not pandas
  - Hypothesis testing: is the progressive-overload trend more than chance (p-value and
    95% range, allowing for carry-over between sessions), and does rep range make a real
    difference to estimated 1RM (Welch's t-test) - explicitly flagged as an
    observational comparison, not a randomized experiment

## Azure SQL and Power BI

The app runs on SQLite. A separate copy of the data lives in Azure SQL Database for
reporting.

![Power BI report: volume over time, volume by muscle group, and last trained date by exercise](docs/images/powerbi-report.png)

- `azure/migrate.py` copies all three tables in one transaction and keeps the original ids
- `azure/compare.py` checks every row and four query results against SQLite; all matched
  on 2026-12-28
- Two of the four queries needed a `GROUP BY` change to run on Azure SQL
- Power BI reads SQL views, so the joins and window functions stay in SQL

**[Download the report as a PDF](docs/powerbi-report.pdf)**. The interactive version is
private, and its table scrolls to show all 15 trained exercises. More detail:
[architecture](docs/ARCHITECTURE.md), [code guide](docs/CODE_GUIDE.md),
[decisions](docs/DECISIONS.md).

## Metrics dictionary

Precise definitions and known limitations for every derived metric - the kind of
documentation a data team expects alongside the numbers themselves.

| Metric | Definition | Limitations / caveats |
|---|---|---|
| **Estimated 1RM** | Epley formula: `weight * (1 + reps / 30)` | Accuracy degrades above ~10-12 reps, where all 1RM formulas diverge from measured maxes |
| **Volume** | `weight x reps`, summed across all sets in a session | Doesn't account for exercise difficulty/leverage - 100 lbs on a Squat isn't equivalent effort to 100 lbs on a Landmine Press |
| **Progressive overload trend (slope)** | OLS regression slope of best-set est. 1RM vs. session index | Describes the data only - see "trend significance" below for whether it's distinguishable from noise |
| **Trend significance** | p-value and 95% CI on the same slope, with an error bar that allows for randomness carrying over between sessions. How much carries over is estimated from all lifts together, and unclear data is assumed to carry over more | Cautious by design, so it misses modest real gains over a few months. Assumes every lift carries over by a similar amount. Each lift is tested on its own, so checking 15 of them can still turn up an occasional false alarm |
| **Plateau flag** | True if no new best-set PR in the last 4 sessions | Fixed lookback window (4) isn't tuned per exercise or training experience level |
| **Muscle group deficit** | `target% - actual%`, where target is an equal share across every muscle group in the catalog | Equal-share is a simplifying assumption - real programming often intentionally weights legs/back higher than arms |
| **Rep-range comparison p-value** | Welch's two-sample t-test on est. 1RM, low-rep (<=6) vs. high-rep (>=8) sets | **Observational, not randomized** - rep range is confounded with training time, so significance shows association, not causation. The Epley formula also tends to inflate est. 1RM at higher reps, which biases this comparison toward high-rep sets |
| **Session-over-session % change / rolling avg / rank** | SQL window functions (`LAG`, `AVG() OVER (ROWS BETWEEN ...)`, `RANK`) over per-session volume | Rolling average window (3 sessions) is fixed, not adaptive to training frequency |

## Running it locally

Tested with Python 3.13.

```bash
pip install -r requirements.txt
streamlit run app.py
```

The repo includes `workouts.db` with the sample data, so the app works right away (the
live demo uses the same file). To regenerate the sample data, delete `workouts.db` first,
then run `python seed_data.py`. Running it on the existing file would add a second copy
of every workout.

Run the tests:

```bash
python -m unittest -v
```

Reproduce the numbers in this README (each takes under a minute):

```bash
python validation/trend_false_alarms.py   # how often the trend test is wrong
python validation/query_speed.py          # query times with and without the index
```

### Optional: copy the data to Azure SQL

The app does not need this. It requires your own Azure SQL database and
[ODBC Driver 18 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server).

```bash
pip install -r azure/requirements.txt
cp .env.example .env          # then fill in your own values
python azure/migrate.py       # preview only
python azure/migrate.py --run
python azure/compare.py
```

## Project structure

```
WRKOUTAHOLIC/
├── app.py               # Streamlit dashboard (six tabs)
├── db.py                # database access layer (all raw SQL lives here)
├── schema.sql           # SQL table and index definitions
├── analytics.py         # pandas/numpy analysis functions
├── inference.py         # hypothesis tests: trend with carry-over, rep-range comparison
├── recommender.py       # greedy heapq next-workout recommender
├── seed_data.py         # generates realistic sample data
├── workouts.db          # SQLite database with the sample data
├── test_*.py            # tests: app, database, inference, recommender, sample data
├── validation/          # scripts that check the trend test and the query speed
├── azure/               # Azure SQL schema, migration, queries, checks
├── docs/                # architecture, code guide, decisions, screenshots
├── .streamlit/          # app theme
└── requirements.txt
```

## Possible extensions

- Export analytics summaries to CSV/Excel for a "weekly report" use case
- Add a REST API layer (FastAPI) in front of the database
