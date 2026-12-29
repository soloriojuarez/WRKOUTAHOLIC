-- Reporting views for Power BI. GO separates batches: CREATE VIEW must be the
-- only statement in its batch. migrate.py splits this file on those lines.

-- One row per set, already joined, so report visuals can share one filter.
CREATE OR ALTER VIEW dbo.vw_set_details AS
SELECT s.id AS set_id, w.workout_date, e.name AS exercise, e.muscle_group,
       s.set_number, s.weight, s.reps, s.weight * s.reps AS volume
FROM dbo.sets s
JOIN dbo.workouts w ON s.workout_id = w.id
JOIN dbo.exercises e ON s.exercise_id = e.id;
GO

-- The window-function query for every exercise at once. PARTITION BY restarts
-- each calculation per exercise, replacing the WHERE e.name = ? filter.
CREATE OR ALTER VIEW dbo.vw_session_volume AS
WITH session_volume AS (
    SELECT exercise, muscle_group, workout_date, SUM(volume) AS volume
    FROM dbo.vw_set_details
    GROUP BY exercise, muscle_group, workout_date
)
SELECT
    exercise,
    muscle_group,
    workout_date,
    volume,
    ROUND(
        (volume - LAG(volume) OVER (PARTITION BY exercise ORDER BY workout_date)) * 100.0
        / NULLIF(LAG(volume) OVER (PARTITION BY exercise ORDER BY workout_date), 0), 1
    ) AS pct_change_vs_prev_session,
    ROUND(AVG(volume) OVER (
        PARTITION BY exercise ORDER BY workout_date
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 1) AS rolling_3session_avg_volume,
    RANK() OVER (PARTITION BY exercise ORDER BY volume DESC) AS volume_rank
FROM session_volume;
GO
