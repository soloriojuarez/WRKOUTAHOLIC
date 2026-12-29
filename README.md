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
- **Statistics:** OLS trend on estimated 1RM with a p-value and 95% confidence interval,
  plus a Welch's t-test across rep ranges, explicitly labeled as observational
- **Algorithm:** a greedy priority-queue (`heapq`) recommender that schedules the most
  under-trained muscle group first
- **Documentation:** a metrics dictionary giving the definition and limitations of every
  derived number
- **Tested:** 11 unit tests covering the recommender and the statistical inference

## Results on the sample data

The demo ships with 3 months of generated training data (52 sessions, 729 sets,
16 exercises). For example, Bench Press estimated 1RM climbs **+1.92 lbs per session
(p = 0.014, 95% CI +0.50 to +3.33)**, a statistically significant upward trend, while
Barbell Row trends down (p = 0.006) and gets a plateau flag with a deload suggestion.

![Stats Lab: regression slope, p-value, and 95% confidence interval for the Bench Press trend](docs/stats-lab.png)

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
| Statistical inference | SciPy | Hypothesis testing (Welch's t-test), regression p-values/confidence intervals |
| Dashboard | Streamlit | Interactive web UI, no separate frontend framework needed |
| Charts | Plotly | Interactive line/bar charts |
| Cloud copy | Azure SQL Database, `pyodbc` | Migrated copy of the data for reporting |
| Reporting | Power BI | One-page report built from Azure SQL views |
| Testing | `unittest` | 11 tests for the recommender and inference modules |

## Features

- **Log workouts** against a real exercise catalog
- **History view** via a full SQL JOIN across all three tables
- **Analytics tab**, including:
  - Estimated 1-rep-max trend per exercise (Epley formula)
  - Total training volume per session
  - Automatic **plateau detection** (no PR in last N sessions)
  - **Progressive overload trend** via NumPy linear regression, not just a chart to eyeball
  - **Muscle group volume balance** over the trailing 30 days, to flag training imbalances
- **Next Workout** tab: a greedy priority-queue algorithm (`heapq`) recommends the next
  session's exercises by always correcting the most under-trained muscle group first
- **Stats Lab** tab:
  - SQL window functions (`LAG`, `RANK`, moving average via `ROWS BETWEEN`) computed
    natively in SQLite, not pandas
  - Hypothesis testing: is the progressive-overload trend statistically significant
    (p-value + 95% CI via `scipy.stats.linregress`), and does rep range make a real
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
| **Progressive overload trend (slope)** | OLS regression slope of best-set est. 1RM vs. session index | A point estimate only - see "trend significance" below for whether it's distinguishable from noise |
| **Trend significance** | p-value and 95% CI on the regression slope (`scipy.stats.linregress`) | Assumes independent, identically distributed residuals; small-N sessions widen the CI a lot |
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
├── schema.sql           # SQL table definitions
├── analytics.py         # pandas/numpy analysis functions
├── inference.py         # hypothesis tests: trend significance, rep-range comparison
├── recommender.py       # greedy heapq next-workout recommender
├── seed_data.py         # generates realistic sample data
├── workouts.db          # SQLite database with the sample data
├── test_inference.py    # unit tests
├── test_recommender.py  # unit tests
├── azure/               # Azure SQL schema, migration, queries, checks
├── docs/                # architecture, code guide, decisions, screenshots
├── .streamlit/          # app theme
└── requirements.txt
```

## Possible extensions

- Export analytics summaries to CSV/Excel for a "weekly report" use case
- Add a REST API layer (FastAPI) in front of the database
