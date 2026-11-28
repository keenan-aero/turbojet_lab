"""Engineering-based scoring and debrief records (SPEC 8.5).

Scores come only from engineering quantities of the steady operating point (thrust
accuracy, temperature margins, TSFC, efficiencies, nozzle pressure ratio) measured
against what the best possible setting achieves, as found with SciPy. There are no
arbitrary game points. Every score is out of 100 and is the sum of the items in its
breakdown.
"""

from dataclasses import dataclass

MAX_SCORE = 100.0


@dataclass(frozen=True)
class Criterion:
    """One pass/fail requirement.

    Fields:
        name: what is required, e.g. "Thrust on target".
        achieved: what the attempt achieved, with units.
        required: the requirement, with units.
        met: whether it was met.
    """

    name: str
    achieved: str
    required: str
    met: bool


@dataclass(frozen=True)
class ScoreItem:
    """One line of the score breakdown.

    Fields:
        name: what the points are for.
        points: points earned.
        max_points: points available.
        basis: how the points were worked out, with the attempt's numbers.
    """

    name: str
    points: float
    max_points: float
    basis: str


@dataclass(frozen=True)
class Debrief:
    """The result of one scored attempt.

    Fields:
        mission_id: mission identifier.
        passed: True when every criterion was met (the mission counts as completed).
        score: total points out of 100.
        summary: one line saying what was achieved, with numbers.
        criteria: tuple of Criterion.
        breakdown: tuple of ScoreItem.
        explanation: one paragraph explaining the result with the attempt's numbers.
    """

    mission_id: str
    passed: bool
    score: float
    summary: str
    criteria: tuple
    breakdown: tuple
    explanation: str


def accuracy_points(value, target, tolerance, max_points):
    """Return points for hitting a target value.

    Inputs:
        value: achieved value.
        target: target value (nonzero).
        tolerance: relative error at which the points reach zero [-].
        max_points: points at exactly the target.
    Output:
        Points: max_points*(1 - |value - target|/(tolerance*|target|)), at least 0.
    """
    error = abs(value - target) / abs(target)  # relative error [-]
    return max_points * max(0.0, 1.0 - error / tolerance)


def share_points(achieved, best, max_points):
    """Return points for a higher-is-better quantity relative to the best achievable.

    Inputs:
        achieved: achieved value (for example a margin or an efficiency).
        best: best achievable value (positive).
        max_points: points when achieved >= best.
    Output:
        Points: max_points*achieved/best, clipped to [0, max_points].
    """
    if best <= 0.0:
        return 0.0
    return max_points * min(max(achieved / best, 0.0), 1.0)


def inverse_share_points(achieved, best, max_points):
    """Return points for a lower-is-better quantity (for example TSFC) relative to the best.

    Inputs:
        achieved: achieved value (positive).
        best: lowest achievable value (positive).
        max_points: points when achieved <= best.
    Output:
        Points: max_points*best/achieved, clipped to [0, max_points].
    """
    if achieved is None or achieved <= 0.0:
        return 0.0
    return max_points * min(max(best / achieved, 0.0), 1.0)


def total(breakdown):
    """Return the total score of a breakdown, rounded to 0.1 point."""
    return round(float(min(sum(item.points for item in breakdown), MAX_SCORE)), 1)


def percent(value, reference):
    """Return 100*(value/reference - 1)."""
    return 100.0 * (value / reference - 1.0)
