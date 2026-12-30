"""
app.py
Streamlit dashboard - the interactive front end. Tabs mirror a typical
workout tracker (Log, History, Exercises) plus an Analytics tab that
replaces the paywalled "Store" tab you'd see in apps like Strong.
"""

import importlib
import sys
import threading
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ACCENT = "#C2410C"

# Every project file the app imports. Add new ones here, or they can go stale.
HELPERS = ("db", "analytics", "recommender", "inference")

st.set_page_config(page_title="WRKOUTAHOLIC", layout="wide")


@st.cache_resource(show_spinner=False)
def helper_state():
    """Shared by every visitor: a lock, and the file versions now in memory."""
    return {"lock": threading.Lock(), "versions": None}


def load_helpers():
    """
    Imports the helper files and makes sure they match the ones on disk.

    Streamlit keeps helpers in memory between page loads. After a code update it
    can leave old ones there, or remove one while a visitor is still importing
    it. Both show up as a KeyError. So one visitor at a time checks for changed
    files, reloads them all together, and tries again if one is removed midway.
    """
    state = helper_state()
    folder = Path(__file__).parent
    with state["lock"]:
        # A file's version is the time it was last changed.
        versions = [(folder / f"{name}.py").stat().st_mtime_ns for name in HELPERS]
        if state["versions"] not in (None, versions):
            for name in HELPERS:
                sys.modules.pop(name, None)
        state["versions"] = versions
        for attempts_left in (4, 3, 2, 1, 0):
            try:
                return [importlib.import_module(name) for name in HELPERS]
            except KeyError:  # removed mid-import: github.com/streamlit/streamlit/issues/6404
                if not attempts_left:
                    raise


db, analytics, recommender, inference = load_helpers()
db.init_db()

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Oswald:wght@500;600;700&family=Inter:wght@400;500;600&display=swap');

html, body, [class*="css"]  { font-family: 'Inter', sans-serif; }

.wrk-header {
    padding-bottom: 1.1rem;
    margin-bottom: 1.5rem;
    border-bottom: 3px solid #C2410C;
}
.wrk-wordmark {
    font-family: 'Oswald', sans-serif;
    font-weight: 700;
    font-size: 2.6rem;
    letter-spacing: 0.03em;
    color: #1C1B1A;
    line-height: 1;
}
.wrk-tagline {
    font-family: 'Inter', sans-serif;
    font-size: 0.8rem;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #C2410C;
    margin-top: 0.35rem;
}

[data-testid="stTab"] {
    font-family: 'Oswald', sans-serif;
    font-weight: 600;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    font-size: 0.82rem;
}

[data-testid="stMetricValue"] { font-family: 'Oswald', sans-serif; font-weight: 600; }

.wrk-badge {
    display: inline-block;
    font-family: 'Inter', sans-serif;
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: #C2410C;
    border: 1px solid #C2410C;
    border-radius: 3px;
    padding: 0.05rem 0.35rem;
    margin-left: 0.4rem;
    vertical-align: middle;
}

div[data-testid="stAppViewContainer"] .block-container { padding-top: 3.5rem !important; max-width: 1100px; }
</style>

<div class="wrk-header">
    <div class="wrk-wordmark">WRKOUTAHOLIC</div>
    <div class="wrk-tagline">No paywalls. Just p-values.</div>
</div>
""", unsafe_allow_html=True)

tab_log, tab_history, tab_exercises, tab_analytics, tab_recommend, tab_stats = st.tabs(
    ["Log Workout", "History", "Exercises", "Analytics", "Next Workout", "Stats Lab"]
)

# ---------------- LOG WORKOUT ----------------
with tab_log:
    st.subheader("Log a set")
    exercises = db.get_all_exercises()
    exercise_names = [e[1] for e in exercises]

    if not exercise_names:
        st.warning("No exercises yet. Add one in the Exercises tab first.")
    else:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            workout_date = st.date_input("Date", value=date.today())
        with col2:
            selected_exercise = st.selectbox("Exercise", exercise_names)
        with col3:
            weight = st.number_input("Weight (lbs)", min_value=0.0, step=2.5)
        with col4:
            reps = st.number_input("Reps", min_value=1, step=1, value=8)

        if st.button("Log Set", type="primary"):
            exercise_id = [e[0] for e in exercises if e[1] == selected_exercise][0]
            set_number = db.log_set_on_date(workout_date.isoformat(), exercise_id, weight, int(reps))
            st.success(f"Logged {selected_exercise} set {set_number}: {weight} lbs x {reps} reps")

# ---------------- HISTORY ----------------
with tab_history:
    st.subheader("Full workout history")
    rows = db.get_all_sets_with_details()
    if rows:
        df = pd.DataFrame(rows, columns=["Date", "Exercise", "Muscle Group", "Set #", "Weight", "Reps"])
        st.dataframe(df.sort_values("Date", ascending=False), use_container_width=True)
    else:
        st.info("No workouts logged yet.")

# ---------------- EXERCISES ----------------
with tab_exercises:
    st.subheader("Exercise library")
    st.caption("NICHE = not typically found in mainstream tracker apps")
    exercises = db.get_all_exercises()
    if exercises:
        df = pd.DataFrame(exercises, columns=["id", "Name", "Muscle Group", "Niche"])
        df["Niche"] = df["Niche"].apply(lambda x: "Niche" if x else "")
        st.dataframe(df[["Name", "Muscle Group", "Niche"]], use_container_width=True)

    with st.expander("Add a new exercise"):
        new_name = st.text_input("Exercise name")
        new_group = st.text_input("Muscle group")
        new_niche = st.checkbox("Niche exercise (not in mainstream apps)")
        if st.button("Add Exercise"):
            if new_name and new_group:
                db.add_exercise(new_name, new_group, new_niche)
                st.success(f"Added {new_name}")
                st.rerun()

# ---------------- ANALYTICS ----------------
with tab_analytics:
    st.subheader("Analytics & Insights")
    st.caption("This tab replaces the 'Store' tab in apps like Strong — insights are free and computed live from your data.")

    exercises = db.get_all_exercises()
    exercise_names = [e[1] for e in exercises]

    if not exercise_names:
        st.info("Log some workouts first to see analytics.")
    else:
        selected = st.selectbox("Choose an exercise to analyze", exercise_names, key="analytics_select")

        best_set_df = analytics.best_set_over_time(selected)
        volume_df = analytics.volume_over_time(selected)

        col1, col2 = st.columns(2)

        with col1:
            st.markdown(f"**{selected} — Estimated 1RM Over Time**")
            if not best_set_df.empty:
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=best_set_df["workout_date"], y=best_set_df["est_1rm"],
                    mode="lines+markers", line=dict(color="#C2410C")
                ))
                fig.update_layout(height=320, margin=dict(l=20, r=20, t=20, b=20))
                st.plotly_chart(fig, use_container_width=True, key="chart_1rm")
            else:
                st.info("No data yet for this exercise.")

        with col2:
            st.markdown(f"**{selected} — Total Volume Per Session**")
            if not volume_df.empty:
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=volume_df["workout_date"], y=volume_df["volume"],
                    mode="lines+markers", line=dict(color="#C2410C")
                ))
                fig.update_layout(height=320, margin=dict(l=20, r=20, t=20, b=20))
                st.plotly_chart(fig, use_container_width=True, key="chart_volume")
            else:
                st.info("No data yet for this exercise.")

        st.divider()
        st.markdown("### Insights")

        trend = analytics.progressive_overload_trend(selected)
        pr = analytics.personal_records(selected)
        is_plateaued = analytics.detect_plateau(selected)

        i1, i2, i3 = st.columns(3)
        with i1:
            if pr:
                st.metric("Personal Record (est. 1RM)", f"{pr['est_1rm']} lbs",
                           help=f"Set on {pr['date']}: {pr['weight']} lbs x {pr['reps']} reps")
        with i2:
            st.metric("Trend", trend["message"] if trend["slope"] is None else f"{trend['slope']:+.1f} lbs/session")
        with i3:
            st.metric("Plateau flag", "Yes" if is_plateaued else "No")

        if trend["slope"] is not None:
            st.write(trend["message"])
            check = inference.trend_significance(selected)
            if trend["direction"] != "flat" and check["significant"] is not None:
                verdict = "is unlikely to be chance" if check["significant"] else "could easily be chance"
                st.caption(f"This {verdict} (p = {check['p_value']:.3f}). The Stats Lab tab has the full test.")
        if is_plateaued:
            st.warning(f"No new PR in your last several {selected} sessions — consider a deload, a rep-range change, or a form check.")

        st.divider()
        st.markdown("### Muscle Group Balance (Last 30 Days)")
        balance_df = analytics.muscle_group_balance(days=30)
        if not balance_df.empty:
            fig = go.Figure(data=[go.Bar(
                x=balance_df["muscle_group"], y=balance_df["volume"],
                marker_color="#C2410C"
            )])
            fig.update_layout(height=320, margin=dict(l=20, r=20, t=20, b=20),
                               yaxis_title="Total Volume (lbs)")
            st.plotly_chart(fig, use_container_width=True, key="chart_muscle_balance")
            st.dataframe(balance_df.rename(columns={
                "muscle_group": "Muscle Group", "volume": "Total Volume", "pct_of_total": "% of Total"
            }), use_container_width=True)
        else:
            st.info("Not enough recent data to compute muscle balance.")

# ---------------- NEXT WORKOUT (RECOMMENDER) ----------------
with tab_recommend:
    st.subheader("Suggested Next Workout")
    st.caption(
        "A greedy priority-queue algorithm (Python `heapq`) that always assigns the next "
        "slot to whichever muscle group is furthest below an equal-share training target, "
        "runs in O(k log g) for a k-exercise session over g muscle groups."
    )

    session_size = st.slider("Exercises in this session", min_value=2, max_value=6, value=4)

    deficits = recommender.muscle_group_deficits()
    if not deficits:
        st.info("Add some exercises in the Exercises tab first.")
    else:
        deficit_df = pd.DataFrame(
            sorted(deficits.items(), key=lambda kv: kv[1], reverse=True),
            columns=["Muscle Group", "Deficit (pct pts below target)"],
        )
        fig = go.Figure(data=[go.Bar(
            x=deficit_df["Muscle Group"], y=deficit_df["Deficit (pct pts below target)"],
            marker_color="#C2410C"
        )])
        fig.update_layout(height=280, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig, use_container_width=True, key="chart_deficits")

        picks = recommender.recommend_next_workout(session_size=session_size)
        if not picks:
            st.info("No deficits to correct right now - training looks balanced.")
        else:
            st.markdown("### Recommended exercises")
            for p in picks:
                recency = "never trained" if p["days_since_trained"] is None else f'{p["days_since_trained"]}d ago'
                niche_badge = '<span class="wrk-badge">Niche</span>' if p["is_niche"] else ""
                st.markdown(
                    f"**{p['exercise']}** ({p['muscle_group']}){niche_badge} — "
                    f"{p['deficit_pct']} pts behind target, last trained {recency}",
                    unsafe_allow_html=True,
                )

# ---------------- STATS LAB ----------------
with tab_stats:
    st.subheader("Statistical Inference & SQL Window Functions")
    st.caption(
        "Goes past descriptive charts: SQL window functions computed natively in the "
        "database, and hypothesis tests (SciPy) that ask whether a pattern is real or noise."
    )

    exercises = db.get_all_exercises()
    exercise_names = [e[1] for e in exercises]

    if not exercise_names:
        st.info("Log some workouts first to see statistical analysis.")
    else:
        selected = st.selectbox("Choose an exercise", exercise_names, key="stats_select")

        st.markdown("### SQL window-function breakdown")
        st.caption(
            "One query: a CTE for per-session volume, `LAG()` for session-over-session "
            "% change, a `ROWS BETWEEN` frame for a 3-session moving average, and `RANK()` "
            "for best sessions — all computed in SQLite, not pandas."
        )
        rows, columns = db.get_session_volume_window_stats(selected)
        if rows:
            window_df = pd.DataFrame(rows, columns=columns).rename(columns={
                "workout_date": "Date", "volume": "Volume",
                "pct_change_vs_prev_session": "% Change vs Prev Session",
                "rolling_3session_avg_volume": "3-Session Rolling Avg",
                "volume_rank": "Volume Rank",
            })
            st.dataframe(window_df.sort_values("Date", ascending=False), use_container_width=True)
        else:
            st.info("No sessions logged yet for this exercise.")

        st.divider()
        st.markdown("### Is the progressive-overload trend statistically significant?")
        st.caption(
            "The Analytics tab fits a straight line. This asks whether that slope is more than "
            "chance. Strength carries over from one session to the next, so a lift that is only "
            "wandering can look like steady progress. An ordinary regression p-value ignores "
            "that and gives false alarms, so this test widens the error bar to allow for it."
        )
        trend_stats = inference.trend_significance(selected)
        if trend_stats["significant"] is None:
            st.info(trend_stats["message"])
        else:
            c1, c2, c3 = st.columns(3)
            c1.metric("Slope (est. 1RM / session)", f"{trend_stats['slope']:+.2f} lbs")
            c2.metric("p-value", f"{trend_stats['p_value']:.4f}")
            c3.metric("95% range (lbs / session)",
                       f"{trend_stats['ci_low']:+.2f} to {trend_stats['ci_high']:+.2f}")
            if trend_stats["significant"]:
                st.success(trend_stats["message"])
            else:
                st.warning(trend_stats["message"])

        st.divider()
        st.markdown("### Rep-range comparison (observational, not a randomized experiment)")
        st.caption(
            "Two-sample Welch's t-test comparing estimated 1RM between low-rep (<=6) and "
            "high-rep (>=8) sets for this exercise. **Caveat, stated deliberately**: rep "
            "range wasn't randomly assigned, and it's confounded with training time - so a "
            "significant result here shows association, not that rep range alone causes it. "
            "A real A/B test would randomize which rep range you trained in each session."
        )
        rep_stats = inference.rep_range_comparison(selected)
        if rep_stats["significant"] is None:
            st.info(rep_stats["message"])
        else:
            c1, c2, c3 = st.columns(3)
            c1.metric("Mean est. 1RM, <=6 reps", f"{rep_stats['mean_est_1rm_low_rep']} lbs",
                       help=f"n={rep_stats['n_low_rep']} sets")
            c2.metric("Mean est. 1RM, >=8 reps", f"{rep_stats['mean_est_1rm_high_rep']} lbs",
                       help=f"n={rep_stats['n_high_rep']} sets")
            c3.metric("p-value", f"{rep_stats['p_value']:.4f}")
            if rep_stats["significant"]:
                st.success(rep_stats["message"])
            else:
                st.warning(rep_stats["message"])
