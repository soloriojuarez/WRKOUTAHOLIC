"""
inference.py
Statistical inference layer - goes past the descriptive regression slope in
analytics.py to answer "is this real, or noise?":

- trend_significance(): a 95% confidence interval and p-value on the
  progressive-overload slope, with an error bar that allows for strength
  carrying over from one session to the next.
- rep_range_comparison(): a two-sample hypothesis test (Welch's t-test)
  comparing estimated 1RM between low- and high-rep sets for an exercise.

WHY NOT AN ORDINARY REGRESSION P-VALUE: the first version used
scipy.stats.linregress, which assumes sessions are independent. They aren't.
A change in strength carries into later sessions, so a lift that only wanders
can look like it is steadily improving. On simulated lifts with no real trend,
that version gave a false alarm far more often than the 5% it promised.
validation/trend_false_alarms.py measures both versions.

IMPORTANT caveat, stated deliberately and not glossed over: rep_range_comparison
is an OBSERVATIONAL comparison, not a randomized experiment. Rep range wasn't
randomly assigned - it's confounded with time (progressive overload means
later sessions differ from earlier ones regardless of rep range), so a
significant result here is evidence of association, not proof that rep
range *causes* the difference. A real A/B test would randomize rep range
assignment across sessions to break that confound.
"""

import numpy as np
from scipy import stats as scipy_stats
from scipy.linalg import cho_solve_banded, cholesky_banded

import analytics
import db

MIN_SESSIONS_FOR_TREND_TEST = 4
CONFIDENCE_LEVEL = 0.95
SIGNIFICANCE_ALPHA = 0.05

# How much of the session-to-session randomness could carry over.
# 0 = each session is just a good or bad day. 1 = every change sticks.
CARRY_OVER_SHARES = np.linspace(0, 1, 21)
# A share is still plausible if its fit is within this much of the best one
# (a one-sided 95% likelihood limit).
PLAUSIBLE_FIT_DROP = scipy_stats.chi2.ppf(0.90, df=1) / 2


def _is_steady(changes: np.ndarray) -> bool:
    """True if every change is the same, so there is no randomness to measure."""
    return np.ptp(changes) < 1e-9


def _fit_randomness(changes: np.ndarray, share: float) -> tuple[float, float]:
    """
    Describes one lift's session-to-session changes as a steady gain plus
    randomness, where `share` of the randomness carries over.

    Returns (size of the randomness as a variance, how well this share fits).
    The fit is a restricted log-likelihood (REML).
    """
    m = len(changes)
    noise = 1 - share
    # Covariance of the changes, in SciPy's banded layout. A change that sticks
    # shows up in one gap between sessions. A good day raises one gap and lowers
    # the next, which is the negative value beside the diagonal.
    chol = cholesky_banded(np.array([np.full(m, -noise), np.full(m, share + 2 * noise)]))

    def solve(v):
        return cho_solve_banded((chol, False), v)

    ones = np.ones(m)
    precision = ones @ solve(ones)
    gain = ones @ solve(changes) / precision
    left_over = changes - gain
    scatter = left_over @ solve(left_over)
    log_det = 2 * np.log(chol[1]).sum()
    fit = -0.5 * (log_det + np.log(precision) + (m - 1) * np.log(scatter))
    return scatter / (m - 1), fit


def carry_over_share(histories) -> float:
    """
    Estimates how much randomness carries over, using every lift together: one
    lift has too few sessions to tell a lasting change from a good day.

    When several shares fit about equally well, this picks the largest. That
    gives wider error bars, so unclear data leads to caution, not a false alarm.
    """
    changes = [np.diff(h) for h in histories if len(h) >= MIN_SESSIONS_FOR_TREND_TEST]
    changes = [c for c in changes if not _is_steady(c)]
    if not changes:
        return 1.0
    fit = np.array([sum(_fit_randomness(c, share)[1] for c in changes)
                    for share in CARRY_OVER_SHARES])
    return float(CARRY_OVER_SHARES[fit >= fit.max() - PLAUSIBLE_FIT_DROP].max())


def trend_test(values, share: float) -> dict:
    """
    Tests the ordinary regression slope of `values` (one per session) against
    zero, allowing for `share` of the randomness to carry over.

    The slope is the usual one. Only its error bar changes, and with share=0
    the result is identical to scipy.stats.linregress.
    """
    changes = np.diff(values)
    m = len(changes)
    # A regression slope is a weighted average of the changes between sessions,
    # with the middle of the history counting most.
    position = np.arange(1, m + 1)
    weights = position * (m + 1 - position)
    weights = weights / weights.sum()
    slope = weights @ changes

    std_error = 0.0
    if not _is_steady(changes):
        randomness, _ = _fit_randomness(changes, share)
        from_carry_over = share * np.sum(weights ** 2)
        from_noise = (1 - share) * np.sum(np.diff(weights, prepend=0, append=0) ** 2)
        std_error = np.sqrt(randomness * (from_carry_over + from_noise))

    dof = m - 1
    if std_error > 0:
        p_value = 2 * scipy_stats.t.sf(abs(slope) / std_error, dof)
    else:
        p_value = 1.0 if abs(slope) < 1e-9 else 0.0
    margin = scipy_stats.t.ppf(1 - (1 - CONFIDENCE_LEVEL) / 2, dof) * std_error
    return {"slope": float(slope), "p_value": float(p_value),
            "ci_low": float(slope - margin), "ci_high": float(slope + margin)}


def trend_significance(exercise_name: str) -> dict:
    """
    Is this exercise's best-set trend distinguishable from no trend? Uses the
    same slope as analytics.progressive_overload_trend, with a 95% CI and
    p-value that allow for carry-over between sessions.
    """
    histories = analytics.best_set_history_by_exercise()
    values = histories.get(exercise_name, [])
    n = len(values)
    if n < MIN_SESSIONS_FOR_TREND_TEST:
        return {
            "significant": None,
            "message": f"Need at least {MIN_SESSIONS_FOR_TREND_TEST} sessions "
                       f"to test significance ({n} so far).",
        }

    share = carry_over_share(histories.values())
    result = trend_test(values, share)
    significant = result["p_value"] < SIGNIFICANCE_ALPHA
    # Round once, so every place that shows these numbers agrees.
    p_value = round(result["p_value"], 4)
    slope, ci_low, ci_high = (round(result[key], 3) for key in ("slope", "ci_low", "ci_high"))
    if significant:
        direction = "increasing" if slope > 0 else "decreasing"
        message = (
            f"Statistically significant {direction} trend (p={p_value:.3f} < "
            f"{SIGNIFICANCE_ALPHA}): slope {slope:+.2f} lbs/session, "
            f"95% CI [{ci_low:+.2f}, {ci_high:+.2f}]."
        )
    else:
        message = (
            f"Not statistically significant (p={p_value:.3f} >= {SIGNIFICANCE_ALPHA}): "
            f"can't distinguish this trend from no trend given only {n} sessions. "
            f"95% CI on slope [{ci_low:+.2f}, {ci_high:+.2f}] includes 0."
        )

    return {
        "significant": bool(significant),
        "slope": slope,
        "p_value": p_value,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "n_sessions": n,
        "carry_over_share": round(share, 2),
        "message": message,
    }


def rep_range_comparison(exercise_name: str, low_max: int = 6, high_min: int = 8) -> dict:
    """
    Welch's two-sample t-test (unequal variances assumed - more defensible
    than Student's t here since low- and high-rep sets have no reason to
    share variance) comparing estimated 1RM between sets done at <= low_max
    reps vs >= high_min reps. See module docstring for the observational
    (non-randomized) caveat.
    """
    rows = db.get_sets_by_rep_range(exercise_name)
    low = [analytics.estimated_1rm(w, r) for w, r in rows if r <= low_max]
    high = [analytics.estimated_1rm(w, r) for w, r in rows if r >= high_min]

    if len(low) < 2 or len(high) < 2:
        return {
            "significant": None,
            "message": f"Not enough sets in both rep ranges yet (low-rep n={len(low)}, "
                       f"high-rep n={len(high)}; need >= 2 in each).",
        }

    t_stat, p_value = scipy_stats.ttest_ind(low, high, equal_var=False)
    mean_low = sum(low) / len(low)
    mean_high = sum(high) / len(high)
    significant = p_value < SIGNIFICANCE_ALPHA

    higher_group = f"<={low_max}-rep" if mean_low > mean_high else f">={high_min}-rep"
    if significant:
        message = (
            f"Statistically significant difference (p={p_value:.3f}): "
            f"{higher_group} sets show higher estimated 1RM on average. "
            f"This is an observational comparison, not a randomized experiment - "
            f"rep range is confounded with training time, so this shows "
            f"association, not that rep range alone causes the difference."
        )
    else:
        message = (
            f"No statistically significant difference (p={p_value:.3f} >= {SIGNIFICANCE_ALPHA}) "
            f"between rep ranges for this exercise given the current sample."
        )

    return {
        "significant": bool(significant),
        "t_statistic": round(float(t_stat), 3),
        "p_value": round(float(p_value), 4),
        "mean_est_1rm_low_rep": round(mean_low, 1),
        "mean_est_1rm_high_rep": round(mean_high, 1),
        "n_low_rep": len(low),
        "n_high_rep": len(high),
        "message": message,
    }
