"""Empirical engineering models, kept apart from the validated cycle (SPEC 14.1 rule 4).

Nothing here is thermodynamics: these are rules of thumb that turn model output
into everyday consequences, and the app labels each one "approximate engineering
rule of thumb" with its source wherever it is shown. Their inputs are sourced values
(realworld/data.py) or values labeled illustrative here.

Simple aircraft take-off model (First Flight, SPEC 15.5): a plane can take off when
the engine's thrust is at least a stated fraction of its weight,
    F >= (T/W)_min * m * g,
with (T/W)_min the lowest take-off thrust-to-weight ratio among jet airliners at
maximum take-off weight (airliner_thrust_to_weight). Wings, runway length and air
density are not modeled.
"""

from realworld import data

# An illustrative small jet for the First Flight mission: not a real aircraft. Its mass
# is chosen so that one engine of this lab needs most, but not all, of its throttle.
ILLUSTRATIVE_JET_MASS = 14000.0  # kg
ILLUSTRATIVE_JET_LABEL = "an illustrative small jet (not a real aircraft)"
RULE_OF_THUMB_LABEL = "approximate engineering rule of thumb"


def takeoff_thrust_required(mass=ILLUSTRATIVE_JET_MASS, thrust_to_weight=None):
    """Return the thrust a plane needs to take off in the simple model [N].

    Inputs:
        mass: aircraft mass [kg].
        thrust_to_weight: least thrust-to-weight ratio [-]; default: the sourced
            airliner minimum (realworld/data.py, airliner_thrust_to_weight).
    Output:
        F_required = (T/W)_min * m * g_n [N].
    """
    ratio = data.value("airliner_thrust_to_weight") if thrust_to_weight is None else thrust_to_weight
    return ratio * mass * data.value("standard_gravity")


def can_take_off(thrust, mass=ILLUSTRATIVE_JET_MASS):
    """Return True when a thrust [N] is enough to take off in the simple model."""
    return thrust >= takeoff_thrust_required(mass)
