"""
seed_data.py
Populates the database with ~3 months of realistic, randomized workout
history so the dashboard has something meaningful to show immediately.
Includes both standard lifts and niche exercises that mainstream apps
(e.g. Strong) typically don't have in their default library.
"""

import random
from datetime import date, timedelta
import db

SAMPLE_DATA_SEED = 42  # the same seed always gives the same sample data

STANDARD_EXERCISES = [
    ("Squat", "Legs", False),
    ("Bench Press", "Push", False),
    ("Deadlift", "Pull", False),
    ("Overhead Press", "Push", False),
    ("Barbell Row", "Pull", False),
    ("Pull-up", "Pull", False),
]

NICHE_EXERCISES = [
    ("Jefferson Curl", "Posterior Chain", True),
    ("Sissy Squat", "Legs", True),
    ("Reverse Nordic Curl", "Legs", True),
    ("Copenhagen Plank", "Core/Adductors", True),
    ("Zercher Squat", "Legs", True),
    ("Landmine Press", "Push", True),
    ("Tibialis Raise", "Legs", True),
    ("Scapular Pull-up", "Pull", True),
    ("Cossack Squat", "Legs", True),
]

ALL_EXERCISES = STANDARD_EXERCISES + NICHE_EXERCISES

# Rough realistic starting weight ranges (lbs) per exercise
START_WEIGHT = {
    "Squat": 135, "Bench Press": 115, "Deadlift": 155, "Overhead Press": 65,
    "Barbell Row": 95, "Pull-up": 0,  # bodyweight
    "Jefferson Curl": 45, "Sissy Squat": 0, "Reverse Nordic Curl": 0,
    "Copenhagen Plank": 0, "Zercher Squat": 95, "Landmine Press": 35,
    "Tibialis Raise": 20, "Scapular Pull-up": 0, "Cossack Squat": 25,
}


def generate_sets(rng: random.Random, extra_gain: float = 0.0):
    """
    Yields (workout_date, exercise_name, set_number, weight, reps) for about
    3 months of training.

    Working weights wander at random. The usual drift averages +0.5 lbs per
    session and the occasional off day averages -0.6, so there is NO real upward
    trend in this data (-0.1 lbs per session). extra_gain adds a known trend,
    which validation/trend_false_alarms.py uses to check the trend test finds it.
    """
    start_date = date(2026, 3, 1)
    end_date = date(2026, 5, 31)

    current_weight = dict(START_WEIGHT)
    day = start_date

    while day <= end_date:
        # Train roughly 3-4 days a week
        if day.weekday() in (0, 1, 3, 5):  # Mon, Tue, Thu, Sat
            for ex_name in rng.sample(list(current_weight), k=4):
                drift = rng.uniform(-2, 3)
                if rng.random() < 0.08:  # occasional deload/off day
                    drift -= rng.uniform(5, 10)
                current_weight[ex_name] = max(0, current_weight[ex_name] + drift + extra_gain)

                num_sets = rng.choice([3, 4])
                for set_num in range(1, num_sets + 1):
                    weight = round(max(0, current_weight[ex_name] + rng.uniform(-5, 5)), 1)
                    reps = rng.choice([5, 6, 8, 8, 10])
                    yield day.isoformat(), ex_name, set_num, weight, reps

        day += timedelta(days=1)


def build():
    db.init_db()

    exercise_ids = {}
    for name, group, niche in ALL_EXERCISES:
        exercise_ids[name] = db.add_exercise(name, group, niche)

    workout_ids = {}
    for workout_date, ex_name, set_num, weight, reps in generate_sets(random.Random(SAMPLE_DATA_SEED)):
        if workout_date not in workout_ids:
            workout_ids[workout_date] = db.add_workout(workout_date)
        db.log_set(workout_ids[workout_date], exercise_ids[ex_name], set_num, weight, reps)

    print(f"Seeded {len(workout_ids)} workout sessions across {len(ALL_EXERCISES)} exercises.")


if __name__ == "__main__":
    build()
