"""
queries.py
Azure SQL versions of four queries from ../db.py. compare.py runs each one and
checks its rows against the original SQLite function of the same name.
"""

# Same logic as SQLite. Runs unchanged apart from the dbo schema prefix.
ALL_SETS_WITH_DETAILS = """
    SELECT w.workout_date, e.name AS exercise, e.muscle_group,
           s.set_number, s.weight, s.reps
    FROM dbo.sets s
    JOIN dbo.workouts w ON s.workout_id = w.id
    JOIN dbo.exercises e ON s.exercise_id = e.id
    ORDER BY w.workout_date
"""

# Changed: GROUP BY includes e.name. SQLite lets you select a column that is
# neither grouped nor aggregated; T-SQL rejects it.
EXERCISE_LAST_TRAINED = """
    SELECT e.name, MAX(w.workout_date) AS last_trained
    FROM dbo.exercises e
    LEFT JOIN dbo.sets s ON s.exercise_id = e.id
    LEFT JOIN dbo.workouts w ON s.workout_id = w.id
    GROUP BY e.id, e.name
"""

# Changed: GROUP BY includes e.name, for the same reason.
EXERCISE_AVG_SESSION_VOLUME = """
    SELECT e.name, AVG(sv.session_volume) AS avg_volume
    FROM dbo.exercises e
    JOIN (
        SELECT s.exercise_id, s.workout_id, SUM(s.weight * s.reps) AS session_volume
        FROM dbo.sets s
        GROUP BY s.exercise_id, s.workout_id
    ) sv ON sv.exercise_id = e.id
    GROUP BY e.id, e.name
"""

# Window functions are standard SQL, so LAG, RANK and ROWS BETWEEN carry over.
SESSION_VOLUME_WINDOW_STATS = """
    WITH session_volume AS (
        SELECT w.workout_date AS workout_date, SUM(s.weight * s.reps) AS volume
        FROM dbo.sets s
        JOIN dbo.workouts w ON s.workout_id = w.id
        JOIN dbo.exercises e ON s.exercise_id = e.id
        WHERE e.name = ?
        GROUP BY w.workout_date
    )
    SELECT
        workout_date,
        volume,
        ROUND(
            (volume - LAG(volume) OVER (ORDER BY workout_date)) * 100.0
            / NULLIF(LAG(volume) OVER (ORDER BY workout_date), 0), 1
        ) AS pct_change_vs_prev_session,
        ROUND(AVG(volume) OVER (
            ORDER BY workout_date ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ), 1) AS rolling_3session_avg_volume,
        RANK() OVER (ORDER BY volume DESC) AS volume_rank
    FROM session_volume
    ORDER BY workout_date
"""
