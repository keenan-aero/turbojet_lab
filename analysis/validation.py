"""Automated validation of the turbojet model (SPEC Section 6).

Regenerate the committed report offline with:

    python -m analysis.validation            # writes results/validation_report.md

Every check_* function is pure: it returns a CheckResult and never writes files, so
the app's Validation page can run the same checks live (SPEC 8.8 and 13). Only
write_report() and main() write.

The conservation checks recompute every balance from the final station states with
the SPEC equations, so they do not rely on the residual object that run_cycle
reports. Entropy generation is likewise recomputed from station T and P.

Approved clarifications of the spec that these checks use (CLAUDE.md, Phase 1):
 - The whole-engine energy balance includes the shaft loss m_dot_a*w_c*(1/eta_m - 1)
   on the outflow side; at eta_m = 1 it is the SPEC 6.2 equation exactly.
 - Entropy uses R_s = cp*(k-1)/k in its pressure term.
 - "Higher eta never reduces thrust" excludes eta_b (at fixed T4, a higher eta_b
   burns less fuel, so slightly less mass leaves the nozzle).
 - "Thrust goes to 0" is read as T4 approaching the value where P5 = P0.
 - "Higher altitude reduces thrust" holds with scale_mass_flow_with_density on.
"""

import argparse
import math
import platform
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import brentq, minimize_scalar

from analysis.textbook_case import (
    EFFICIENCY_DEFINITIONS,
    EFFICIENCY_OVER_HEAT_INPUT,
    EFFICIENCY_OVER_KE_GAIN,
    NOT_APPLICABLE,
    TEXTBOOK_CASE,
)
from thermo import EngineInputs, run_cycle
from thermo.atmosphere import altitude_for_pressure, isa_temperature
from thermo.constants import (
    INPUT_RANGES,
    J_PER_KJ,
    K_AIR,
    S_GEN_TOLERANCE,
    SCRIPTED_DURATION,
    SCRIPTED_THROTTLE_SCHEDULE,
    W_PER_KW,
)
from thermo.dynamics import solver_convergence
from thermo.gas import gas_properties

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REPORT_PATH = REPO_ROOT / "results" / "validation_report.md"

TEXTBOOK_NAME = "Borgnakke & Sonntag, Fundamentals of Thermodynamics, 10th ed."

PASS = "pass"
FAIL = "fail"
SKIPPED = "skipped"
STATUS_LABELS = {PASS: "PASS", FAIL: "FAIL", SKIPPED: "SKIPPED (TODO)"}

# Random sampling (SPEC 6.1 and 6.2 require at least 200 input sets).
MINIMUM_RANDOM_CASES = 200
RANDOM_CASES_PER_MODEL = 250
RANDOM_SEED = 310
SECOND_LAW_SEED = 42
MAX_DRAWS_PER_CASE = 200  # give up if valid operating points are rarer than this
MODEL_COMBINATIONS = (("cold_air", True), ("cold_air", False), ("two_gas", True), ("two_gas", False))
GAS_MODELS = ("cold_air", "two_gas")

# Pass criteria.
RELATIVE_MACHINE_TOLERANCE = 1e-12  # -, mass and whole-engine energy residuals
COMPONENT_ENERGY_TOLERANCE = 1e-9  # kJ/kg air, round-off on enthalpies of order 1e3 kJ/kg
ANALYTICAL_EFFICIENCY_TOLERANCE = 1e-12  # -, relative
OPTIMUM_PRESSURE_RATIO_TOLERANCE = 1e-4  # -, relative; set by the optimizer tolerance below
THRUST_ROUND_OFF = 1e-8  # N, allowance when comparing nearly equal thrusts
VANISHING_THRUST_FRACTION = 1e-3  # -, thrust 1e-6 K above the critical T4 vs full thrust
SPOOL_AGREEMENT_TOLERANCE = 1e-3  # -, SPEC 5: histories agree to < 0.1 %

# Check settings.
SUB_UNIT_EFFICIENCY = 0.9  # -, efficiency used to show s_gen > 0 below 1
SECOND_LAW_FLIGHT_SPEED = 150.0  # m/s, so the diffuser has a process to generate entropy
BRAYTON_PRESSURE_RATIOS = (2.0, 4.0, 8.0, 12.0, 20.0, 30.0, 40.0)
BRAYTON_T4 = (1200.0, 1400.0, 1800.0)  # K
OPTIMUM_T4 = (1000.0, 1200.0, 1400.0, 1600.0, 1800.0, 2000.0)  # K
OPTIMIZER_BOUNDS = (1.5, 100.0)  # -, pressure-ratio search interval
OPTIMIZER_XATOL = 1e-6  # -, pressure-ratio tolerance of minimize_scalar
CRITICAL_T4_BRACKET = (600.0, 1400.0)  # K, brackets the T4 where P5 = P0 at default inputs
CRITICAL_T4_XTOL = 1e-11  # K
CRITICAL_T4_MARGINS = (1.0, 1e-2, 1e-4, 1e-6)  # K above the critical T4
BELOW_CRITICAL_MARGIN = 1.0  # K below the critical T4
EFFICIENCY_SWEEP_POINTS = 13
SWEPT_EFFICIENCIES = ("eta_d", "eta_c", "eta_t", "eta_n", "eta_m")
LIMIT_OPERATING_POINTS = (
    ("static, sea level", {"V0": 0.0}),
    ("250 m/s at 8 km", {"V0": 250.0, "altitude": 8000.0}),
    ("150 m/s, two-gas, r_p 20, T4 1600 K", {"V0": 150.0, "gas_model": "two_gas", "r_p": 20.0, "T4": 1600.0}),
)
ALTITUDES = (0.0, 5000.0, 11000.0, 15000.0, 20000.0)  # m
ALTITUDE_FLIGHT_SPEEDS = (0.0, 250.0)  # m/s
SPOOL_TAUS = (0.5, 2.0, 5.0)  # s
N_PER_KN = 1000.0  # N/kN, table units

# Adiabatic devices: (name, efficiency field, inlet station, outlet station, hot section?).
ADIABATIC_DEVICES = (
    ("diffuser", "eta_d", "0", "2", False),
    ("compressor", "eta_c", "2", "3", False),
    ("turbine", "eta_t", "4", "5", True),
    ("nozzle", "eta_n", "5", "6", True),
)


@dataclass(frozen=True)
class Table:
    """A table of numbers for the report and the Validation page.

    Fields:
        title: caption.
        columns: column headers, with units.
        formats: format spec per column ("" prints the value as is).
        rows: tuple of row tuples of raw values (numbers, strings, bools or None).
    """

    title: str
    columns: tuple
    formats: tuple
    rows: tuple


@dataclass(frozen=True)
class CheckResult:
    """Outcome of one SPEC Section 6 check.

    Fields:
        item: SPEC Section 6 item number.
        title: short name.
        status: PASS, FAIL or SKIPPED.
        criterion: what must hold, in words.
        summary: the headline result, with its key number.
        tables: supporting tables.
        notes: interpretation notes and approved clarifications.
    """

    item: int
    title: str
    status: str
    criterion: str
    summary: str
    tables: tuple = ()
    notes: tuple = ()

    @property
    def passed(self):
        """Return True when the check ran and passed."""
        return self.status == PASS


# --- Inputs ---------------------------------------------------------------------


def ideal_cycle_inputs(**overrides):
    """Return inputs for the ideal textbook cycle.

    Inputs:
        overrides: EngineInputs fields to change.
    Output:
        EngineInputs with every efficiency 1, no combustor loss, cold-air-standard
        properties, no fuel mass and V0 = 0 unless overridden.
    Equation: none.
    """
    values = {
        "V0": 0.0,
        "eta_d": 1.0,
        "eta_c": 1.0,
        "eta_b": 1.0,
        "dp_b_frac": 0.0,
        "eta_t": 1.0,
        "eta_m": 1.0,
        "eta_n": 1.0,
        "gas_model": "cold_air",
        "include_fuel_mass": False,
    }
    values.update(overrides)
    return EngineInputs(**values)


def random_inputs(rng, **overrides):
    """Draw one input set uniformly from the SPEC 4.2 ranges.

    Inputs:
        rng: numpy Generator.
        overrides: fields to hold fixed.
    Output:
        EngineInputs.
    Equation: none.
    """
    values = {name: float(rng.uniform(low, high)) for name, (low, high) in INPUT_RANGES.items()}
    values.update(overrides)
    return EngineInputs(**values)


def random_valid_cases(count, seed, **overrides):
    """Return physically valid random operating points.

    Points that run_cycle marks as physically invalid (for example P5 <= P0) are
    redrawn, because their balances describe no real engine.

    Inputs:
        count: number of valid cases wanted [-].
        seed: random seed [-].
        overrides: fields to hold fixed.
    Output:
        List of (EngineInputs, CycleResult) pairs.
    Equation: none.
    """
    rng = np.random.default_rng(seed)
    cases = []
    draws = 0
    while len(cases) < count:
        draws += 1
        if draws > MAX_DRAWS_PER_CASE * count:
            raise RuntimeError(f"Too few valid operating points for {overrides}")
        inputs = random_inputs(rng, **overrides)
        result = run_cycle(inputs)
        if result.valid:
            cases.append((inputs, result))
    return cases


def random_samples(cases_per_model=RANDOM_CASES_PER_MODEL, seed=RANDOM_SEED):
    """Draw the shared random samples for checks 1 to 4.

    Inputs:
        cases_per_model: valid cases per gas-model and fuel-mass combination [-].
        seed: random seed [-].
    Output:
        Dict keyed by (gas_model, include_fuel_mass) of case lists.
    Equation: none.
    """
    return {
        (gas_model, fuel_mass): random_valid_cases(
            cases_per_model, seed, gas_model=gas_model, include_fuel_mass=fuel_mass
        )
        for gas_model, fuel_mass in MODEL_COMBINATIONS
    }


def _all_cases(samples):
    """Flatten the sample dict into one list of (inputs, result) pairs."""
    return [case for cases in samples.values() for case in cases]


def _status(condition):
    """Return PASS if condition is true, else FAIL."""
    return PASS if condition else FAIL


def _model_label(gas_model, fuel_mass):
    """Return a readable label for a model combination."""
    return gas_model.replace("_", "-"), "included" if fuel_mass else "excluded"


# --- Independent recomputation from station states -------------------------------


def mass_residual(inputs, result):
    """Return the mass-conservation residual from the station mass flows.

    Inputs:
        inputs: EngineInputs.
        result: CycleResult.
    Output:
        m_dot_out - (m_dot_a + fuel added) [kg/s]; fuel adds no mass when
        include_fuel_mass is False (SPEC 4.1, assumption 11).
    Equation:
        m_dot_6 - (m_dot_0 + m_dot_f) = 0.
    """
    fuel_added = result.m_dot_f if inputs.include_fuel_mass else 0.0
    return result.stations["6"].m_dot - (result.stations["0"].m_dot + fuel_added)  # m_out - (m_a + m_f)


def energy_flows(inputs, result, include_shaft_loss=True):
    """Return the whole-engine energy inflow and outflow from the end states.

    Inputs:
        inputs: EngineInputs.
        result: CycleResult.
        include_shaft_loss: add the bearing loss to the outflow (approved correction).
    Output:
        (energy_in [kW], energy_out [kW]).
    Equation:
        in  = m_dot_a*(cp_c*T0 + V0^2/2000) + m_dot_f*eta_b*LHV
        out = m_dot_out*(cp_h*T6 + V6^2/2000) + m_dot_a*w_c*(1/eta_m - 1)
    """
    gas_cold, gas_hot = gas_properties(inputs.gas_model)
    s0, s6 = result.stations["0"], result.stations["6"]
    energy_in = s0.m_dot * (gas_cold.cp * s0.T + s0.V**2 / (2.0 * J_PER_KJ)) + (
        result.m_dot_f * inputs.eta_b * inputs.LHV
    )  # m_a*(cp_c*T0 + V0^2/2000) + m_f*eta_b*LHV
    energy_out = s6.m_dot * (gas_hot.cp * s6.T + s6.V**2 / (2.0 * J_PER_KJ))  # m_out*(cp_h*T6 + V6^2/2000)
    if include_shaft_loss:
        energy_out += result.m_dot_a * result.w_c * (1.0 / inputs.eta_m - 1.0)  # W_loss = m_a*w_c*(1/eta_m - 1)
    return energy_in, energy_out


def component_residuals(inputs, result):
    """Return each device's energy residual from its inlet and outlet states.

    Inputs:
        inputs: EngineInputs.
        result: CycleResult.
    Output:
        Dict of residuals [kJ/kg air]: inlet enthalpy + work or heat - outlet enthalpy.
    Equations:
        diffuser:   cp_c*T0 + V0^2/2000 = cp_c*T2
        compressor: cp_c*T2 + w_c = cp_c*T3
        combustor:  cp_c*T3 + q_in = (1 + f)*cp_h*T4, and q_in = f*eta_b*LHV
        turbine:    (1 + f)*cp_h*T4 - w_t = (1 + f)*cp_h*T5
        nozzle:     cp_h*T5 = cp_h*T6 + V6^2/2000
    """
    gas_cold, gas_hot = gas_properties(inputs.gas_model)
    cp_c, cp_h = gas_cold.cp, gas_hot.cp
    st = result.stations
    mass_ratio = st["6"].m_dot / st["0"].m_dot  # (1 + f), or 1 without fuel mass
    inlet_kinetic = st["0"].V ** 2 / (2.0 * J_PER_KJ)  # V0^2/2000 [kJ/kg]
    exit_kinetic = st["6"].V ** 2 / (2.0 * J_PER_KJ)  # V6^2/2000 [kJ/kg]
    return {
        "diffuser": cp_c * st["0"].T + inlet_kinetic - cp_c * st["2"].T,
        "compressor": cp_c * st["2"].T + result.w_c - cp_c * st["3"].T,
        "combustor": cp_c * st["3"].T + result.q_in - mass_ratio * cp_h * st["4"].T,
        "combustor heat": result.q_in - result.f * inputs.eta_b * inputs.LHV,
        "turbine": mass_ratio * cp_h * st["4"].T - result.w_t - mass_ratio * cp_h * st["5"].T,
        "nozzle": cp_h * st["5"].T - (cp_h * st["6"].T + exit_kinetic),
    }


COMPONENT_EQUATIONS = {
    "diffuser": "cp_c*T0 + V0^2/2000 = cp_c*T2",
    "compressor": "cp_c*T2 + w_c = cp_c*T3",
    "combustor": "cp_c*T3 + q_in = (1 + f)*cp_h*T4",
    "combustor heat": "q_in = f*eta_b*LHV",
    "turbine": "(1 + f)*cp_h*(T4 - T5) = w_t",
    "nozzle": "cp_h*T5 = cp_h*T6 + V6^2/2000",
}


def entropy_generation(inputs, result, device):
    """Recompute a device's entropy generation from its station T and P.

    Inputs:
        inputs: EngineInputs.
        result: CycleResult.
        device: "diffuser", "compressor", "turbine" or "nozzle".
    Output:
        s_gen [kJ/(kg*K)].
    Equation:
        s_gen = cp*ln(T_out/T_in) - R_s*ln(P_out/P_in), R_s = cp*(k - 1)/k.
    """
    _, _, inlet, outlet, hot = next(entry for entry in ADIABATIC_DEVICES if entry[0] == device)
    gas = gas_properties(inputs.gas_model)[1 if hot else 0]
    R_s = gas.cp * (gas.k - 1.0) / gas.k  # R_s = cp*(k - 1)/k
    a, b = result.stations[inlet], result.stations[outlet]
    return gas.cp * math.log(b.T / a.T) - R_s * math.log(b.P / a.P)  # cp*ln(T2/T1) - R_s*ln(P2/P1)


# --- Checks 1 to 4: conservation and the second law ------------------------------


def check_mass_conservation(samples):
    """SPEC 6.1: mass is conserved for every random operating point.

    Inputs:
        samples: output of random_samples().
    Output:
        CheckResult.
    Equation:
        m_dot_out - (m_dot_a + m_dot_f) = 0; mass flow is constant within the cold
        section (stations 0, 2, 3) and the hot section (4, 5, 6).
    """
    rows = []
    worst = 0.0
    ok = True
    for (gas_model, fuel_mass), cases in samples.items():
        absolute = max(abs(mass_residual(inputs, result)) for inputs, result in cases)
        relative = max(abs(mass_residual(inputs, result)) / result.m_dot_a for inputs, result in cases)
        sections_constant = all(
            r.stations["0"].m_dot == r.stations["2"].m_dot == r.stations["3"].m_dot
            and r.stations["4"].m_dot == r.stations["5"].m_dot == r.stations["6"].m_dot
            for _, r in cases
        )
        passed = relative < RELATIVE_MACHINE_TOLERANCE and sections_constant and len(cases) >= MINIMUM_RANDOM_CASES
        ok = ok and passed
        worst = max(worst, relative)
        rows.append((*_model_label(gas_model, fuel_mass), len(cases), absolute, relative, sections_constant, passed))
    return CheckResult(
        item=1,
        title="Mass conservation",
        status=_status(ok),
        criterion=(
            f"m_dot_out - (m_dot_a + m_dot_f) = 0 to machine precision (relative residual < "
            f"{RELATIVE_MACHINE_TOLERANCE:g}) for at least {MINIMUM_RANDOM_CASES} random valid input sets."
        ),
        summary=f"Largest relative mass residual {worst:.2e} over {sum(map(len, samples.values()))} operating points.",
        tables=(
            Table(
                "Mass residual by model",
                ("Gas model", "Fuel mass", "Cases", "max |residual| [kg/s]", "max relative", "Sections constant", "Pass"),
                ("", "", "d", ".2e", ".2e", "", ""),
                tuple(rows),
            ),
        ),
        notes=("With fuel mass excluded (textbook mode), fuel adds no mass, so the check is m_dot_out = m_dot_a.",),
    )


def check_energy_balance(samples, unit_mechanical_samples):
    """SPEC 6.2: the whole-engine energy balance closes for every random point.

    Inputs:
        samples: output of random_samples().
        unit_mechanical_samples: dict gas model -> cases with eta_m = 1.
    Output:
        CheckResult.
    Equation:
        m_dot_a*(cp_c*T0 + V0^2/2000) + m_dot_f*eta_b*LHV
            = (m_dot_a + m_dot_f)*(cp_h*T6 + V6^2/2000) + m_dot_a*w_c*(1/eta_m - 1).
    """
    rows = []
    ok = True
    worst = 0.0
    for (gas_model, fuel_mass), cases in samples.items():
        residuals = []
        for inputs, result in cases:
            energy_in, energy_out = energy_flows(inputs, result)
            residuals.append(abs(energy_in - energy_out) / energy_in)  # |in - out|/in
        largest = max(residuals)
        passed = largest < RELATIVE_MACHINE_TOLERANCE and len(cases) >= MINIMUM_RANDOM_CASES
        ok = ok and passed
        worst = max(worst, largest)
        rows.append((*_model_label(gas_model, fuel_mass), len(cases), largest, float(np.mean(residuals)), passed))

    spec_rows = []
    for gas_model, cases in unit_mechanical_samples.items():
        residuals = []
        for inputs, result in cases:
            energy_in, energy_out = energy_flows(inputs, result, include_shaft_loss=False)
            residuals.append(abs(energy_in - energy_out) / energy_in)
        largest = max(residuals)
        passed = largest < RELATIVE_MACHINE_TOLERANCE
        ok = ok and passed
        spec_rows.append((gas_model.replace("_", "-"), len(cases), largest, passed))

    return CheckResult(
        item=2,
        title="Whole-engine energy balance",
        status=_status(ok),
        criterion=(
            f"Energy in = energy out with relative residual < {RELATIVE_MACHINE_TOLERANCE:g} for at least "
            f"{MINIMUM_RANDOM_CASES} random valid input sets per model."
        ),
        summary=f"Largest relative energy residual {worst:.2e}.",
        tables=(
            Table(
                "Relative residual |in - out|/in, eta_m random in [0.9, 1] (shaft loss on the outflow side)",
                ("Gas model", "Fuel mass", "Cases", "max relative", "mean relative", "Pass"),
                ("", "", "d", ".2e", ".2e", ""),
                tuple(rows),
            ),
            Table(
                "SPEC 6.2 equation exactly as written (no shaft-loss term), eta_m = 1, fuel mass included",
                ("Gas model", "Cases", "max relative", "Pass"),
                ("", "d", ".2e", ""),
                tuple(spec_rows),
            ),
        ),
        notes=(
            "Approved correction: with eta_m < 1 the shaft loses m_dot_a*w_c*(1/eta_m - 1) to bearing friction, "
            "which leaves the control volume, so it is added to the outflow side. At eta_m = 1 the term is zero "
            "and the balance is the SPEC 6.2 equation as written (second table).",
            "With fuel mass excluded, the outflow mass is m_dot_a; the fuel energy m_dot_f*eta_b*LHV still enters.",
        ),
    )


def check_component_balances(samples):
    """SPEC 6.3: every device balances energy, and turbine power = compressor power/eta_m.

    Inputs:
        samples: output of random_samples().
    Output:
        CheckResult.
    Equations:
        See component_residuals(); shaft: W_t = W_c/eta_m.
    """
    cases = _all_cases(samples)
    largest = {name: 0.0 for name in COMPONENT_EQUATIONS}
    shaft_relative = 0.0
    for inputs, result in cases:
        for name, value in component_residuals(inputs, result).items():
            largest[name] = max(largest[name], abs(value))
        turbine_power = result.performance.turbine_power
        compressor_power = result.performance.compressor_power
        shaft_relative = max(
            shaft_relative, abs(turbine_power - compressor_power / inputs.eta_m) / turbine_power
        )  # |W_t - W_c/eta_m|/W_t
    rows = [
        (name, COMPONENT_EQUATIONS[name], largest[name], COMPONENT_ENERGY_TOLERANCE, largest[name] < COMPONENT_ENERGY_TOLERANCE)
        for name in COMPONENT_EQUATIONS
    ]
    shaft_ok = shaft_relative < RELATIVE_MACHINE_TOLERANCE
    ok = all(row[-1] for row in rows) and shaft_ok
    return CheckResult(
        item=3,
        title="Component energy balances",
        status=_status(ok),
        criterion=(
            f"Inlet enthalpy + work or heat = outlet enthalpy for each device (|residual| < "
            f"{COMPONENT_ENERGY_TOLERANCE:g} kJ/kg air), and W_t = W_c/eta_m (relative < {RELATIVE_MACHINE_TOLERANCE:g})."
        ),
        summary=(
            f"Largest device residual {max(largest.values()):.2e} kJ/kg; turbine-compressor power mismatch "
            f"{shaft_relative:.2e} (relative), over {len(cases)} operating points."
        ),
        tables=(
            Table(
                "Device energy residuals [kJ/kg air] over all random cases",
                ("Device", "Balance", "max |residual|", "Tolerance", "Pass"),
                ("", "", ".2e", ".0e", ""),
                tuple(rows),
            ),
            Table(
                "Shaft power balance",
                ("Quantity", "max relative |W_t - W_c/eta_m|/W_t", "Tolerance", "Pass"),
                ("", ".2e", ".0e", ""),
                (("turbine vs compressor power", shaft_relative, RELATIVE_MACHINE_TOLERANCE, shaft_ok),),
            ),
        ),
    )


def check_second_law(samples, cases_per_model=RANDOM_CASES_PER_MODEL):
    """SPEC 6.4: s_gen >= 0 for every adiabatic device; s_gen = 0 exactly when its efficiency is 1.

    Inputs:
        samples: output of random_samples().
        cases_per_model: random cases per device, gas model and efficiency setting [-].
    Output:
        CheckResult.
    Equation:
        s_gen = cp*ln(T_out/T_in) - R_s*ln(P_out/P_in) >= 0, with tolerance 1e-12.
    """
    cases = _all_cases(samples)
    rows = []
    ok = True
    for device, eta_field, *_ in ADIABATIC_DEVICES:
        random_min = min(entropy_generation(inputs, result, device) for inputs, result in cases)
        negatives = sum(entropy_generation(inputs, result, device) < -S_GEN_TOLERANCE for inputs, result in cases)
        at_unity = 0.0
        below_unity_min = math.inf
        for gas_model in GAS_MODELS:
            for inputs, result in random_valid_cases(
                cases_per_model, SECOND_LAW_SEED, gas_model=gas_model, **{eta_field: 1.0}
            ):
                at_unity = max(at_unity, abs(entropy_generation(inputs, result, device)))
            for inputs, result in random_valid_cases(
                cases_per_model,
                SECOND_LAW_SEED + 1,
                gas_model=gas_model,
                V0=SECOND_LAW_FLIGHT_SPEED,
                **{eta_field: SUB_UNIT_EFFICIENCY},
            ):
                below_unity_min = min(below_unity_min, entropy_generation(inputs, result, device))
        passed = negatives == 0 and at_unity <= S_GEN_TOLERANCE and below_unity_min > S_GEN_TOLERANCE
        ok = ok and passed
        rows.append((device, random_min, negatives, at_unity, below_unity_min, passed))
    return CheckResult(
        item=4,
        title="Second law",
        status=_status(ok),
        criterion=(
            f"s_gen >= 0 (within {S_GEN_TOLERANCE:g}) for every adiabatic device across random inputs; "
            f"|s_gen| <= {S_GEN_TOLERANCE:g} when that device's efficiency is 1, and s_gen > 0 when it is "
            f"{SUB_UNIT_EFFICIENCY}."
        ),
        summary="No negative entropy generation; s_gen vanishes exactly at unit efficiency for every device.",
        tables=(
            Table(
                "Entropy generation [kJ/(kg*K)]",
                (
                    "Device",
                    "min s_gen, random inputs",
                    "Cases with s_gen < 0",
                    "max |s_gen| at eta = 1",
                    f"min s_gen at eta = {SUB_UNIT_EFFICIENCY}",
                    "Pass",
                ),
                ("", ".3e", "d", ".2e", ".3e", ""),
                tuple(rows),
            ),
        ),
        notes=(
            "s_gen is recomputed from station temperatures and pressures with R_s = cp*(k-1)/k (approved), so "
            "an isentropic process gives exactly zero.",
            f"The eta = {SUB_UNIT_EFFICIENCY} runs use V0 = {SECOND_LAW_FLIGHT_SPEED:g} m/s so the diffuser has "
            "a process; at V0 = 0 the diffuser does nothing and s_gen = 0 at any eta_d.",
            "The combustor is skipped: it adds heat, so its entropy change is not an entropy generation.",
        ),
    )


# --- Checks 5 and 6: closed-form results ------------------------------------------


def brayton_efficiency(r_p, k=K_AIR):
    """Return the ideal Brayton thermal efficiency.

    Inputs:
        r_p: pressure ratio [-].
        k: specific heat ratio [-].
    Output:
        eta_th [-].
    Equation:
        eta_th = 1 - 1/r_p^((k-1)/k).
    """
    return 1.0 - 1.0 / r_p ** ((k - 1.0) / k)  # eta_th = 1 - 1/r_p^((k-1)/k)


def optimal_pressure_ratio(T4, T2, k=K_AIR):
    """Return the pressure ratio that maximizes ideal static specific thrust.

    Inputs:
        T4: turbine inlet temperature [K].
        T2: compressor inlet temperature [K].
        k: specific heat ratio [-].
    Output:
        r_p,opt [-].
    Equation:
        r_p,opt = (T4/T2)^(k/(2(k-1))).
    """
    return (T4 / T2) ** (k / (2.0 * (k - 1.0)))  # r_opt = (T4/T2)^(k/(2(k-1)))


def check_brayton_efficiency():
    """SPEC 6.5: the ideal static cycle reproduces the Brayton efficiency.

    Output:
        CheckResult.
    Equation:
        eta_th = 1 - 1/r_p^((k-1)/k) with all efficiencies 1, V0 = 0, cold air, no fuel mass.
    """
    rows = []
    for T4 in BRAYTON_T4:
        for r_p in BRAYTON_PRESSURE_RATIOS:
            model = run_cycle(ideal_cycle_inputs(r_p=r_p, T4=T4)).performance.eta_th
            analytical = brayton_efficiency(r_p)
            rows.append((r_p, T4, model, analytical, abs(model - analytical) / analytical))
    worst = max(row[-1] for row in rows)
    return CheckResult(
        item=5,
        title="Ideal Brayton efficiency",
        status=_status(worst < ANALYTICAL_EFFICIENCY_TOLERANCE),
        criterion=(
            f"With all efficiencies 1, V0 = 0, cold air and no fuel mass, eta_th = 1 - 1/r_p^((k-1)/k) "
            f"(relative error < {ANALYTICAL_EFFICIENCY_TOLERANCE:g})."
        ),
        summary=f"Largest relative error {worst:.2e} over {len(rows)} cases.",
        tables=(
            Table(
                "Thermal efficiency, model vs closed form",
                ("r_p [-]", "T4 [K]", "eta_th model [-]", "eta_th analytical [-]", "relative error"),
                ("g", ".0f", ".12f", ".12f", ".2e"),
                tuple(rows),
            ),
        ),
        notes=("The ideal efficiency depends only on r_p, so it is the same at every T4, as the table shows.",),
    )


def check_optimal_pressure_ratio():
    """SPEC 6.6: the numerical optimum pressure ratio matches the closed form.

    Output:
        CheckResult.
    Equation:
        r_p,opt = (T4/T2)^(k/(2(k-1))); the numerical optimum maximizes F/m_dot_a with
        scipy.optimize.minimize_scalar (bounded).
    """
    rows = []
    for T4 in OPTIMUM_T4:
        T2 = run_cycle(ideal_cycle_inputs(T4=T4)).stations["2"].T
        analytical = optimal_pressure_ratio(T4, T2)
        solution = minimize_scalar(
            lambda r_p, T4=T4: -run_cycle(ideal_cycle_inputs(r_p=r_p, T4=T4)).performance.specific_thrust,
            bounds=OPTIMIZER_BOUNDS,
            method="bounded",
            options={"xatol": OPTIMIZER_XATOL},
        )
        rows.append((T4, T2, analytical, float(solution.x), abs(solution.x - analytical) / analytical, -solution.fun))
    worst = max(row[4] for row in rows)
    return CheckResult(
        item=6,
        title="Optimal pressure ratio",
        status=_status(worst < OPTIMUM_PRESSURE_RATIO_TOLERANCE),
        criterion=(
            "In the ideal static cycle, specific thrust peaks at r_p,opt = (T4/T2)^(k/(2(k-1))); the optimum "
            f"found with minimize_scalar agrees to a relative error below {OPTIMUM_PRESSURE_RATIO_TOLERANCE:g}."
        ),
        summary=f"Largest relative difference {worst:.2e} across T4 = {OPTIMUM_T4[0]:.0f} to {OPTIMUM_T4[-1]:.0f} K.",
        tables=(
            Table(
                "Optimum pressure ratio, sea level, V0 = 0",
                ("T4 [K]", "T2 [K]", "r_p,opt analytical [-]", "r_p,opt numerical [-]", "relative error", "max F/m_dot_a [N*s/kg]"),
                (".0f", ".2f", ".5f", ".5f", ".2e", ".2f"),
                tuple(rows),
            ),
        ),
        notes=(
            f"The optimizer tolerance is xatol = {OPTIMIZER_XATOL:g} on r_p; the specific-thrust curve is flat at its "
            "peak, so agreement is limited by the optimizer, not the model.",
        ),
    )


# --- Check 7: textbook reference case ---------------------------------------------


def textbook_inputs(case):
    """Return model inputs that reproduce a textbook example's ideal cycle.

    Inputs:
        case: TextbookCase.
    Output:
        EngineInputs for the ideal cycle at the textbook's P0, T0, V0, r_p, T4 and m_dot_a.
    Equations:
        altitude = ISA altitude where P_ISA = P0; delta_T_amb = T0 - T_ISA(altitude).
    """
    altitude = altitude_for_pressure(case.P0)
    return ideal_cycle_inputs(
        altitude=altitude,
        delta_T_amb=case.T0 - isa_temperature(altitude),  # dT = T0 - T_ISA(h)
        V0=case.V0,
        r_p=case.r_p,
        T4=case.T4,
        m_dot_a=case.m_dot_a,
    )


def _propulsive_efficiency_comparison(case, performance):
    """Pick the model efficiency that matches the book's propulsive-efficiency formula.

    Inputs:
        case: TextbookCase with expected_propulsive_efficiency set.
        performance: Performance of the model run.
    Output:
        (row label, model value or None, note or None); the value is None when the
        case does not say which definition the book uses.
    Equations:
        W_P/Q_in = F*V0/(m_dot_f*LHV) = eta_o;  W_P/dKE = F*V0/dKE = eta_p.
    """
    if case.propulsive_efficiency_definition == EFFICIENCY_OVER_HEAT_INPUT:
        return "propulsive efficiency, W_P/Q_in = eta_o [-]", performance.eta_o, None
    if case.propulsive_efficiency_definition == EFFICIENCY_OVER_KE_GAIN:
        return "propulsive efficiency, W_P/dKE = eta_p [-]", performance.eta_p, None
    return (
        "propulsive efficiency (definition not set) [-]",
        None,
        "Set propulsive_efficiency_definition in analysis/textbook_case.py to the book's formula "
        f"({' or '.join(EFFICIENCY_DEFINITIONS)}).",
    )


def check_textbook_case(case=TEXTBOOK_CASE):
    """SPEC 6.7: reproduce the Borgnakke & Sonntag (10th ed.) ideal jet-propulsion example.

    Inputs:
        case: TextbookCase, or None until the book's numbers are entered.
    Output:
        CheckResult; SKIPPED when case is None.
    Equations:
        Station temperatures, pressures, the compressor work w_c and V6 are compared
        directly with run_cycle's values. Propulsive power W_P = F*V0. The book's
        propulsive efficiency is compared with eta_o (if defined as W_P/Q_in) or eta_p
        (if defined as W_P/dKE), as the case states, or noted as not applicable (see
        analysis/textbook_case.py).
    """
    if case is None:
        return CheckResult(
            item=7,
            title="Textbook reference case",
            status=SKIPPED,
            criterion=f"Reproduce the ideal jet-propulsion cycle example from {TEXTBOOK_NAME}",
            summary=(
                "TODO: the textbook numbers are not entered yet. Fill in TEXTBOOK_CASE in "
                "analysis/textbook_case.py with the book's numbers; this check then runs automatically."
            ),
            notes=("Textbook numbers are never invented; the check waits for the values from the book.",),
        )

    result = run_cycle(textbook_inputs(case))
    performance = result.performance
    notes = [
        "The model uses cp = 1.005 kJ/(kg*K) (SPEC 4.1); the book uses 1.004, a 0.1 % difference.",
    ]
    if case.book_states:
        notes.append(
            "Station labels are the model's (SPEC 4.4); the book's state numbers are in brackets ("
            + ", ".join(f"book {book} = station {station}" for station, book in sorted(case.book_states.items()))
            + ")."
        )

    def label(symbol, station, unit):
        """Row label, with the book's state number when it is known."""
        book = case.book_states.get(station)
        return f"{symbol}{station}" + (f" (book {symbol}{book})" if book else "") + f" [{unit}]"

    comparisons = [(label("T", station, "K"), expected, result.stations[station].T) for station, expected in case.expected_T.items()]
    comparisons += [(label("P", station, "kPa"), expected, result.stations[station].P) for station, expected in case.expected_P.items()]
    if case.expected_w_c is not None:
        comparisons.append(("compressor work w_c [kJ/kg]", case.expected_w_c, result.w_c))
    if case.expected_V6 is not None:
        comparisons.append((label("V", "6", "m/s"), case.expected_V6, result.stations["6"].V))
    if case.expected_propulsive_power is not None:
        comparisons.append(
            ("propulsive power F*V0 [kW]", case.expected_propulsive_power, performance.thrust * case.V0 / W_PER_KW)
        )
    if case.expected_propulsive_efficiency is not None:
        name, model, note = _propulsive_efficiency_comparison(case, performance)
        comparisons.append((name, case.expected_propulsive_efficiency, model))
        if note:
            notes.append(note)
    elif case.propulsive_efficiency_definition == NOT_APPLICABLE:
        notes.append(
            "Propulsive efficiency: not applicable; the example gives none"
            + (" (it is static, V0 = 0, so the propulsive power F*V0 is zero)." if case.V0 == 0 else ".")
        )
    rows = []
    for name, expected, model in comparisons:
        error = abs(model - expected) / abs(expected) if model is not None else math.inf
        rows.append((name, expected, model, error, error <= case.relative_tolerance))
    ok = bool(rows) and all(row[-1] for row in rows)
    return CheckResult(
        item=7,
        title="Textbook reference case",
        status=_status(ok),
        criterion=f"Every quantity within {100.0 * case.relative_tolerance:g} % of the textbook value ({case.source}).",
        summary=f"Largest relative difference {max(row[3] for row in rows):.2e}." if rows else "No expected values given.",
        tables=(
            Table(
                f"{case.source}: model vs textbook",
                ("Quantity", "Textbook", "Model", "relative difference", "Pass"),
                ("", ".6g", ".6g", ".2e", ""),
                tuple(rows),
            ),
        ),
        notes=tuple(notes),
    )


# --- Check 8: limiting behavior ----------------------------------------------------


def _thrust(inputs):
    """Return the net thrust [N] at the given inputs."""
    return run_cycle(inputs).performance.thrust


def check_limiting_behavior():
    """SPEC 6.8: thrust vanishes at the no-thrust T4, efficiencies help, altitude hurts.

    Output:
        CheckResult with three tables (one per claim).
    Equations:
        T4,crit solves P5(T4) = P0 (brentq); thrust is evaluated just above it.
        Thrust is evaluated on an efficiency sweep and an altitude sweep.
    """
    # (a) Thrust -> 0 as T4 falls to the value where P5 = P0.
    vanishing_rows = []
    vanishing_ok = True
    for gas_model in GAS_MODELS:

        def nozzle_margin(T4, gas_model=gas_model):
            result = run_cycle(EngineInputs(T4=T4, gas_model=gas_model))
            return result.stations["5"].P - result.stations["0"].P  # P5 - P0 [kPa]

        critical = brentq(nozzle_margin, *CRITICAL_T4_BRACKET, xtol=CRITICAL_T4_XTOL)
        full = _thrust(EngineInputs(gas_model=gas_model))
        near = [_thrust(EngineInputs(T4=critical + margin, gas_model=gas_model)) for margin in CRITICAL_T4_MARGINS]
        below = _thrust(EngineInputs(T4=critical - BELOW_CRITICAL_MARGIN, gas_model=gas_model))
        decreasing = all(later < earlier for earlier, later in zip(near, near[1:]))
        passed = decreasing and 0.0 <= near[-1] < VANISHING_THRUST_FRACTION * full and below == 0.0
        vanishing_ok = vanishing_ok and passed
        vanishing_rows.append((gas_model.replace("_", "-"), critical, *near, below, full, passed))

    # (b) Higher component efficiency never reduces thrust.
    efficiency_rows = []
    efficiency_ok = True
    for eta_field in SWEPT_EFFICIENCIES:
        low, high = INPUT_RANGES[eta_field]
        for label, point in LIMIT_OPERATING_POINTS:
            thrusts = [_thrust(EngineInputs(**{**point, eta_field: eta})) for eta in np.linspace(low, high, EFFICIENCY_SWEEP_POINTS)]
            smallest_step = float(np.min(np.diff(thrusts)))
            passed = smallest_step >= -THRUST_ROUND_OFF and thrusts[-1] >= thrusts[0]
            efficiency_ok = efficiency_ok and passed
            efficiency_rows.append((eta_field, label, low, thrusts[0] / N_PER_KN, thrusts[-1] / N_PER_KN, smallest_step, passed))
    eta_b_low = _thrust(EngineInputs(eta_b=INPUT_RANGES["eta_b"][0]))
    eta_b_high = _thrust(EngineInputs(eta_b=INPUT_RANGES["eta_b"][1]))

    # (c) Altitude: thrust falls when the air flow follows ambient density.
    altitude_rows = []
    altitude_series = {}
    for scaled in (True, False):
        for V0 in ALTITUDE_FLIGHT_SPEEDS:
            altitude_series[(scaled, V0)] = [
                _thrust(EngineInputs(altitude=altitude, V0=V0, scale_mass_flow_with_density=scaled)) for altitude in ALTITUDES
            ]
    for index, altitude in enumerate(ALTITUDES):
        altitude_rows.append(
            (altitude, *(altitude_series[(scaled, V0)][index] / N_PER_KN for scaled in (True, False) for V0 in ALTITUDE_FLIGHT_SPEEDS))
        )
    altitude_ok = all(np.all(np.diff(altitude_series[(True, V0)]) < 0.0) for V0 in ALTITUDE_FLIGHT_SPEEDS)

    ok = vanishing_ok and efficiency_ok and altitude_ok
    speeds = ALTITUDE_FLIGHT_SPEEDS
    return CheckResult(
        item=8,
        title="Limiting behavior",
        status=_status(ok),
        criterion=(
            "(a) Thrust falls to 0 as T4 approaches the value where turbine work leaves no nozzle pressure ratio "
            "(P5 = P0). (b) Raising eta_d, eta_c, eta_t, eta_n or eta_m never reduces thrust. (c) Thrust falls "
            "with altitude when the air flow follows ambient density."
        ),
        summary=(
            f"(a) {'pass' if vanishing_ok else 'FAIL'}: thrust 1e-6 K above the critical T4 is "
            f"at most {max(row[5] for row in vanishing_rows):.3g} N. "
            f"(b) {'pass' if efficiency_ok else 'FAIL'}: {len(efficiency_rows)} sweeps, none decreasing. "
            f"(c) {'pass' if altitude_ok else 'FAIL'}: thrust falls monotonically from 0 to 20 km."
        ),
        tables=(
            Table(
                "(a) Thrust near the no-thrust turbine inlet temperature (default inputs, static, sea level)",
                (
                    "Gas model",
                    "T4 where P5 = P0 [K]",
                    "F at +1 K [N]",
                    "F at +1e-2 K [N]",
                    "F at +1e-4 K [N]",
                    "F at +1e-6 K [N]",
                    "F at -1 K [N]",
                    "F at T4 = 1400 K [N]",
                    "Pass",
                ),
                ("", ".6f", ".4g", ".4g", ".4g", ".4g", ".4g", ".6g", ""),
                tuple(vanishing_rows),
            ),
            Table(
                f"(b) Thrust over each efficiency's range ({EFFICIENCY_SWEEP_POINTS} points from its lower bound to 1)",
                ("Efficiency", "Operating point", "Lower bound", "F at lower bound [kN]", "F at eta = 1 [kN]", "Smallest step [N]", "Pass"),
                ("", "", "g", ".3f", ".3f", ".4g", ""),
                tuple(efficiency_rows),
            ),
            Table(
                "(c) Thrust vs altitude [kN], default inputs",
                (
                    "Altitude [m]",
                    *(f"density-scaled m_dot, V0 = {V0:g} m/s" for V0 in speeds),
                    *(f"fixed m_dot, V0 = {V0:g} m/s" for V0 in speeds),
                ),
                (".0f", ".3f", ".3f", ".3f", ".3f"),
                tuple(altitude_rows),
            ),
        ),
        notes=(
            "(a) Approved reading of SPEC 6.8: the turbine always supplies exactly the compressor work, so the "
            "no-thrust limit is the T4 at which the turbine exit pressure has fallen to ambient (P5 = P0). Below "
            "it the engine is flagged invalid and the jet velocity is 0.",
            "(b) eta_b is excluded (approved): at fixed T4 a higher combustion efficiency burns less fuel, so less "
            f"mass leaves the nozzle. Static sea-level thrust is {eta_b_low / N_PER_KN:.3f} kN at eta_b = "
            f"{INPUT_RANGES['eta_b'][0]:g} and {eta_b_high / N_PER_KN:.3f} kN at eta_b = 1 "
            f"({100.0 * (eta_b_high / eta_b_low - 1.0):+.2f} %).",
            "(c) With a fixed m_dot_a input the cycle sees P0 only through pressure ratios, so thrust depends on "
            "T0 alone: it rises as the air cools up to 11 km and is flat in the isothermal layer above. The "
            "density-scaled option (scale_mass_flow_with_density) models an engine that swallows a fixed "
            "volume flow, which is what the altitude claim describes.",
        ),
    )


# --- Check 9: spool-up solver stability ----------------------------------------------


def check_spool_stability():
    """SPEC 5 and 6.9: time histories agree to < 0.1 % when the numerics are refined.

    Output:
        CheckResult.
    Equation:
        max |a - b|/max(|b|, floor) over T4, m_dot_a, m_dot_f and thrust, for RK45 at
        tolerances halved, fixed step dt vs dt/2, and RK45 vs fixed step.
    """
    rows = []
    for tau in SPOOL_TAUS:
        differences = solver_convergence(EngineInputs(), SCRIPTED_THROTTLE_SCHEDULE, SCRIPTED_DURATION, tau=tau)
        values = (
            differences["rk45_tolerance_halved"],
            differences["fixed_step_halved"],
            differences["rk45_vs_fixed_step"],
        )
        rows.append((tau, *values, all(value < SPOOL_AGREEMENT_TOLERANCE for value in values)))
    worst = max(max(row[1:4]) for row in rows)
    schedule = ", ".join(f"{throttle:.0%} at {time:g} s" for time, throttle in SCRIPTED_THROTTLE_SCHEDULE)
    return CheckResult(
        item=9,
        title="Spool-up solver stability",
        status=_status(all(row[-1] for row in rows)),
        criterion=(
            f"Time histories change by less than {SPOOL_AGREEMENT_TOLERANCE:.1%} when the RK45 tolerances or the "
            "fixed time step are halved."
        ),
        summary=f"Largest relative change {worst:.2e} (limit {SPOOL_AGREEMENT_TOLERANCE:.0e}).",
        tables=(
            Table(
                f"Maximum relative difference over T4, m_dot_a, m_dot_f and thrust (scripted run: {schedule}; "
                f"{SCRIPTED_DURATION:g} s)",
                ("tau [s]", "RK45, tolerances halved", "fixed step, dt halved", "RK45 vs fixed step", "Pass"),
                ("g", ".2e", ".2e", ".2e", ""),
                tuple(rows),
            ),
        ),
        notes=(
            "Quasi-steady model: only T4 and the air flow change with time; each instant is a steady cycle.",
            "The fixed-step update uses the exact solution of the lag equation over each step, so halving the "
            "step changes the history only by round-off; RK45 agrees with it to its tolerance.",
        ),
    )


# --- Running and reporting ---------------------------------------------------------


def run_all_checks(cases_per_model=RANDOM_CASES_PER_MODEL, seed=RANDOM_SEED):
    """Run every SPEC Section 6 check, in item order, without writing files.

    Inputs:
        cases_per_model: random valid cases per model combination [-] (at least 200).
        seed: random seed [-].
    Output:
        List of nine CheckResult.
    Equation: none.
    """
    samples = random_samples(cases_per_model, seed)
    unit_mechanical = {
        gas_model: random_valid_cases(cases_per_model, seed + 1, gas_model=gas_model, eta_m=1.0) for gas_model in GAS_MODELS
    }
    return [
        check_mass_conservation(samples),
        check_energy_balance(samples, unit_mechanical),
        check_component_balances(samples),
        check_second_law(samples, cases_per_model),
        check_brayton_efficiency(),
        check_optimal_pressure_ratio(),
        check_textbook_case(),
        check_limiting_behavior(),
        check_spool_stability(),
    ]


def format_cell(value, spec):
    """Format one table cell for Markdown.

    Inputs:
        value: number, string, bool or None.
        spec: format spec ("" prints the value as is).
    Output:
        String; None and NaN print as "n/a", bools as "yes"/"no".
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "n/a"
    if isinstance(value, bool | np.bool_):
        return "yes" if value else "no"
    if isinstance(value, str) or not spec:
        return str(value)
    return format(value, spec)


def format_table(table):
    """Return a table as Markdown lines.

    Input:
        table: Table.
    Output:
        List of strings.
    """
    lines = [f"*{table.title}*", "", "| " + " | ".join(table.columns) + " |", "|" + "---|" * len(table.columns)]
    for row in table.rows:
        lines.append("| " + " | ".join(format_cell(value, spec) for value, spec in zip(row, table.formats)) + " |")
    return lines + [""]


def format_report(results, cases_per_model=RANDOM_CASES_PER_MODEL, seed=RANDOM_SEED):
    """Return the validation report as Markdown text.

    Inputs:
        results: list of CheckResult.
        cases_per_model, seed: the sampling settings used [-].
    Output:
        Markdown string.
    """
    lines = [
        "# Validation report",
        "",
        f"Generated by `python -m analysis.validation` on {date.today().isoformat()} with Python "
        f"{platform.python_version()}, NumPy {np.__version__} and SciPy {scipy.__version__}.",
        "",
        f"Random samples: {cases_per_model} physically valid operating points per gas-model and fuel-mass "
        f"combination (seed {seed}), drawn uniformly from the SPEC 4.2 input ranges. Balances are recomputed "
        "from the final station states, independently of the residuals that run_cycle reports.",
        "",
        "## Summary",
        "",
        "| Item | Check | Status | Result |",
        "|---|---|---|---|",
    ]
    for result in results:
        lines.append(f"| {result.item} | {result.title} | {STATUS_LABELS[result.status]} | {result.summary} |")
    lines.append("")
    for result in results:
        lines += [
            f"## {result.item}. {result.title}",
            "",
            f"**Criterion:** {result.criterion}",
            "",
            f"**Result: {STATUS_LABELS[result.status]}.** {result.summary}",
            "",
        ]
        for table in result.tables:
            lines += format_table(table)
        lines += [f"- {note}" for note in result.notes]
        if result.notes:
            lines.append("")
    return "\n".join(lines)


def write_report(results, path=DEFAULT_REPORT_PATH, cases_per_model=RANDOM_CASES_PER_MODEL, seed=RANDOM_SEED):
    """Write the Markdown report (offline use only; the app never calls this).

    Inputs:
        results: list of CheckResult.
        path: file to write; its folder is created if needed.
        cases_per_model, seed: the sampling settings used.
    Output:
        The path written.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(format_report(results, cases_per_model, seed), encoding="utf-8")
    return path


def main(argv=None):
    """Command-line entry point: run every check and write the report.

    Input:
        argv: argument list, or None to read the command line.
    Output:
        Exit code: 0 if no check failed, 1 otherwise.
    """
    parser = argparse.ArgumentParser(description="Run the SPEC Section 6 validation checks.")
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT_PATH, help="report path")
    parser.add_argument("--cases", type=int, default=RANDOM_CASES_PER_MODEL, help="random cases per model (>= 200)")
    parser.add_argument("--seed", type=int, default=RANDOM_SEED, help="random seed")
    arguments = parser.parse_args(argv)
    if arguments.cases < MINIMUM_RANDOM_CASES:
        parser.error(f"--cases must be at least {MINIMUM_RANDOM_CASES} (SPEC 6.1 and 6.2)")

    results = run_all_checks(arguments.cases, arguments.seed)
    path = write_report(results, arguments.output, arguments.cases, arguments.seed)
    for result in results:
        print(f"{result.item}. {result.title:32s} {STATUS_LABELS[result.status]:15s} {result.summary}")
    print(f"Wrote {path}")
    return 1 if any(result.status == FAIL for result in results) else 0


if __name__ == "__main__":
    sys.exit(main())
