-- Azure SQL (T-SQL) version of ../schema.sql.
-- Same three tables, with types SQLite does not have (DATE, BIT, NVARCHAR).

IF OBJECT_ID(N'dbo.exercises', N'U') IS NULL
CREATE TABLE dbo.exercises (
    id INT IDENTITY(1,1) CONSTRAINT PK_exercises PRIMARY KEY,
    name NVARCHAR(100) NOT NULL CONSTRAINT UQ_exercises_name UNIQUE,
    muscle_group NVARCHAR(50) NOT NULL,
    is_niche BIT NOT NULL CONSTRAINT DF_exercises_is_niche DEFAULT 0
);

IF OBJECT_ID(N'dbo.workouts', N'U') IS NULL
CREATE TABLE dbo.workouts (
    id INT IDENTITY(1,1) CONSTRAINT PK_workouts PRIMARY KEY,
    workout_date DATE NOT NULL
);

-- weight is FLOAT because SQLite's REAL is the same 8-byte floating-point
-- number, so results can be compared directly between the two databases.
IF OBJECT_ID(N'dbo.sets', N'U') IS NULL
CREATE TABLE dbo.sets (
    id INT IDENTITY(1,1) CONSTRAINT PK_sets PRIMARY KEY,
    workout_id INT NOT NULL
        CONSTRAINT FK_sets_workouts REFERENCES dbo.workouts (id),
    exercise_id INT NOT NULL
        CONSTRAINT FK_sets_exercises REFERENCES dbo.exercises (id),
    set_number INT NOT NULL,
    weight FLOAT NOT NULL,
    reps INT NOT NULL
);
