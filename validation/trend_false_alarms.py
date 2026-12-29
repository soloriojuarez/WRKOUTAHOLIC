"""
trend_false_alarms.py
Checks the trend test on simulated lifts where the right answer is known.

Part 1 simulates lifters with the same generator as the sample data: first with
no real trend, then with a known gain added every session. A trustworthy test
rarely reports a trend in the first group and often finds it in the others.

Part 2 repeats the no-trend check while changing how much randomness carries
over from one session to the next, because real lifters may differ from the
sample data.

    python validation/trend_false_alarms.py                  # under a minute
    python validation/trend_false_alarms.py --lifters 100    # faster, rougher

Part 1 only scores lifts that start at 65 lbs or more. Lighter ones can hit the
generator's 0 lb floor, which pushes them upward, so they do have a real trend.
"""

import argparse
import random
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).parent.parent))

import analytics
import inference
import seed_data

GENERATOR_DRIFT = -0.1  # the generator's own average gain, in lbs per session
SCORED_LIFTS = [name for name, start in seed_data.START_WEIGHT.items() if start >= 65]


def best_sets(sets) -> dict:
    """Best estimated 1RM per session for every lift, as the app computes it."""
    best = defaultdict(dict)
    for day, lift, _set_number, weight, reps in sets:
        one_rm = analytics.estimated_1rm(weight, reps)
        best[lift][day] = max(one_rm, best[lift].get(day, 0))
    return {lift: list(by_day.values()) for lift, by_day in best.items()}


def flagged(histories: dict, scored) -> np.ndarray:
    """Counts (lifts tested, flagged by regression, flagged by this app)."""
    share = inference.carry_over_share(histories.values())
    counts = np.zeros(3, dtype=int)
    for lift in scored:
        values = histories.get(lift, [])
        if len(values) < inference.MIN_SESSIONS_FOR_TREND_TEST:
            continue
        ordinary = stats.linregress(range(len(values)), values).pvalue
        ours = inference.trend_test(values, share)["p_value"]
        counts += [1, ordinary < inference.SIGNIFICANCE_ALPHA, ours < inference.SIGNIFICANCE_ALPHA]
    return counts


def sample_data_lifter(seed: int, gain: float) -> np.ndarray:
    """One lifter from the sample data generator, gaining `gain` lbs per session."""
    sets = seed_data.generate_sets(random.Random(seed), gain - GENERATOR_DRIFT)
    return flagged(best_sets(sets), SCORED_LIFTS)


def trendless_lifter(seed: int, share: float) -> np.ndarray:
    """One lifter with 15 lifts of 14 sessions, no trend, and a chosen carry-over."""
    rng = np.random.default_rng(seed)
    lasting = np.cumsum(rng.normal(size=(15, 14)), axis=1) * np.sqrt(share)
    one_day = rng.normal(size=(15, 14)) * np.sqrt(1 - share)
    return flagged(dict(enumerate(lasting + one_day)), range(15))


def report(label: str, counts: np.ndarray):
    tested, ordinary, ours = counts
    print(f"{label:>22}  {tested:>6,}  {ordinary / tested:>19.1%}  {ours / tested:>15.1%}")


def main():
    parser = argparse.ArgumentParser(description="Measure the trend test's false alarms.")
    parser.add_argument("--lifters", type=int, default=400, help="simulated lifters per row")
    lifters = parser.parse_args().lifters
    header = f"{'':>22}  {'lifts':>6}  {'ordinary regression':>19}  {'this app':>15}"

    with ProcessPoolExecutor() as pool:  # one lifter per task, on every CPU core
        def simulate(lifter, setting):
            return sum(pool.map(lifter, range(1000, 1000 + lifters), repeat(setting), chunksize=10))

        print("Part 1: how often each test reports a trend, by the real gain per session")
        print(header)
        for gain in (0, 2, 3, 4):
            report("none (false alarms)" if gain == 0 else f"+{gain} lbs",
                   simulate(sample_data_lifter, gain))

        print("\nPart 2: false alarms with no real trend, by how much randomness carries over")
        print(header)
        for share in (0, 0.25, 0.5, 0.75, 1):
            report(f"{share:.0%}", simulate(trendless_lifter, share))


if __name__ == "__main__":
    main()
