"""Turbine blade creep-life meter (SPEC 14.7.4): a sourced rule of thumb, labeled approximate.

Hot-section parts run near their temperature limits, so their creep life is very
sensitive to temperature: "a temperature increase of about 15 deg C reduces the creep
life of a part by half" (TU Graz Aeroengine Safety, realworld/data.py,
blade_life_halving). The meter applies the rule to the turbine inlet temperature,
assuming the blade cooling does not change, so blade metal and gas temperatures rise
together. It reports how fast life is used compared with running exactly at the
blade limit, not hours of life: real blade lives depend on stress, cooling and
material, which the model does not have.
"""

import math

from realworld import data

HALVING = data.value("blade_life_halving")  # K, temperature rise that halves creep life
RULE_LABEL = "approximate engineering rule of thumb"


def life_rate(T4, T_limit):
    """Return the creep-life use rate relative to running at the blade limit [-].

    Equation:
        rate = 2^((T4 - T_limit)/15 K): 1 at the limit, 2 at 15 K above it, 0.5 at 15 K below.
    """
    return 2.0 ** ((T4 - T_limit) / HALVING)


def life_used(times, T4s, T_limit):
    """Return the life used over a run, in hours at the blade limit (trapezoid rule).

    Inputs:
        times: sample times [s], increasing; T4s: turbine inlet temperature at each [K].
    Output:
        Equivalent hours at the blade limit [h].
    """
    total = 0.0
    for k in range(1, len(times)):
        rate = 0.5 * (life_rate(T4s[k - 1], T_limit) + life_rate(T4s[k], T_limit))
        total += rate * (times[k] - times[k - 1]) / 3600.0
    return total


def temperature_above_limit(rate):
    """Inverse of life_rate: the temperature difference T4 - T_limit [K] for a rate."""
    return HALVING * math.log2(rate)
