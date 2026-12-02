"""Failures for the Failure Simulator and the failure missions (SPEC 14.7.4 and 14.8).

Pure functions, no Streamlit. A failure changes the engine's inputs the way the real
failure would, and the cycle then shows its consequences:
    bird strike / foreign-object damage: damaged compressor blades, so a lower
        compressor efficiency (the compressor fault size of Engine Diagnosis);
    overtemperature: a fuel-control fault drives T4 above the blade limit (to the
        limit + 150 K, the Combustor Lab's rich-sweep end point);
    flameout: the flame goes out (lean blowout); there is no heat, so the turbine
        cannot drive the compressor and the steady model has no operating point;
    fuel starvation: the fuel runs out; the flame goes out the same way.
Compressor stall and surge are explained, not simulated: the steady model has no
compressor map (SPEC 14.7.4).

What Went Wrong? (Pilot) hides one of four failures in a test engine and asks which
it was, from the station readings before and after.
"""

import random
from dataclasses import dataclass, replace

from analysis.combustor_lab import RICH_SWEEP_MARGIN
from game.diagnosis import FAULT_RANGES
from game.missions import steady_point

SIMULATED = ("bird_strike", "overtemperature", "flameout", "fuel_starvation")
STOPS_ENGINE = frozenset({"flameout", "fuel_starvation"})
FULL_THROTTLE = 100  # %
BIRD_STRIKE_ETA_C = sum(FAULT_RANGES["compressor"]) / 2.0  # -, middle of Engine Diagnosis's compressor fault
TURBINE_DAMAGE_ETA_T = sum(FAULT_RANGES["turbine"]) / 2.0  # -, middle of its turbine fault
NOZZLE_DAMAGE_ETA_N = sum(FAULT_RANGES["nozzle"]) / 2.0  # -, middle of its nozzle fault
WHAT_WENT_WRONG = ("bird_strike", "overtemperature", "turbine_damage", "nozzle_damage")


def overtemperature_T4(design):
    """T4 [K] a failed fuel control drives the engine to: the blade limit + 150 K."""
    return design.T_blade_limit + RICH_SWEEP_MARGIN


def inject(failure, controls):
    """Return the control values after a failure.

    Inputs:
        failure: one of SIMULATED.
        controls: dict of the bench's control values (EngineInputs fields, "throttle", "tau").
    Output:
        (new controls dict, engine_stops: bool).
    """
    if failure not in SIMULATED:
        raise ValueError(f"unknown failure {failure!r}")
    new = dict(controls)
    if failure == "bird_strike":
        new["eta_c"] = min(controls["eta_c"], BIRD_STRIKE_ETA_C)
    elif failure == "overtemperature":
        new["T4"] = controls["T_blade_limit"] + RICH_SWEEP_MARGIN
        new["throttle"] = FULL_THROTTLE
    return new, failure in STOPS_ENGINE


def faulty_design(failure, design):
    """EngineInputs with one of the What Went Wrong? failures applied."""
    if failure == "bird_strike":
        return replace(design, eta_c=BIRD_STRIKE_ETA_C)
    if failure == "overtemperature":
        return replace(design, T4=overtemperature_T4(design))
    if failure == "turbine_damage":
        return replace(design, eta_t=TURBINE_DAMAGE_ETA_T)
    if failure == "nozzle_damage":
        return replace(design, eta_n=NOZZLE_DAMAGE_ETA_N)
    raise ValueError(f"unknown failure {failure!r}")


@dataclass(frozen=True)
class Case:
    """One What Went Wrong? case: the failure, and the engine before and after it (full throttle)."""

    failure: str
    healthy: object  # CycleResult
    faulty: object  # CycleResult
    choices: tuple


def new_case(design, rng=None):
    """Draw a What Went Wrong? case for an engine design (EngineInputs at full throttle)."""
    rng = rng or random.Random()
    failure = rng.choice(WHAT_WENT_WRONG)
    choices = list(WHAT_WENT_WRONG)
    rng.shuffle(choices)
    return Case(failure=failure, healthy=steady_point(design, FULL_THROTTLE),
                faulty=steady_point(faulty_design(failure, design), FULL_THROTTLE), choices=tuple(choices))


def check(case, answer):
    """Return True when the answer names the hidden failure."""
    return answer == case.failure


def changes(before, after):
    """Return the main changes a failure makes: thrust [kN], TSFC [g/(kN s)] and each station's T [K] and P [kPa]."""
    def thrust(result):
        return result.performance.thrust / 1000.0

    out = {"thrust": (thrust(before), thrust(after)),
           "tsfc": (before.performance.tsfc_g_per_kN_s, after.performance.tsfc_g_per_kN_s)}
    for station in ("2", "3", "4", "5", "6"):
        out[f"T{station}"] = (before.stations[station].T, after.stations[station].T)
        out[f"P{station}"] = (before.stations[station].P, after.stations[station].P)
    return out
