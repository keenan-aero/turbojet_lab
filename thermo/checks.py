"""Input checks, operating limits and physical-validity warnings (SPEC 7).

Warnings are returned as data and never raised, so an invalid operating point can
always be displayed.
"""

import math
import numbers
from dataclasses import dataclass

from thermo.atmosphere import ambient_conditions
from thermo.constants import (
    F_STOICHIOMETRIC,
    GAS_MODELS,
    INPUT_RANGES,
    S_GEN_TOLERANCE,
    T3_LIMIT,
    T_BLADE_CAUTION_MARGIN,
)
from thermo.gas import gas_properties

SEVERITY_INFO = "info"
SEVERITY_CAUTION = "caution"
SEVERITY_CRITICAL = "critical"

# Outlet station of each adiabatic device, used to locate second-law warnings.
_OUTLET_STATION = {"diffuser": "2", "compressor": "3", "turbine": "5", "nozzle": "6"}

_NUMERIC_INPUTS = tuple(INPUT_RANGES) + ("LHV", "T_blade_limit")


@dataclass(frozen=True)
class EngineWarning:
    """One structured warning.

    Fields:
        severity: "info", "caution" or "critical".
        message: text for the user.
        station: affected station label, or None for the whole engine.
        code: stable identifier for tests and the UI.
        physically_invalid: True when the operating point itself is not physical,
            as opposed to physical but outside an operating limit.
    """

    severity: str
    message: str
    station: str | None
    code: str
    physically_invalid: bool = False


def _invalid_input(message, code):
    """Build a critical warning for an input the model cannot compute.

    Inputs:
        message: text for the user.
        code: stable identifier.
    Output:
        EngineWarning.
    Equation: none.
    """
    return EngineWarning(SEVERITY_CRITICAL, message, None, code, physically_invalid=True)


def check_input_errors(inputs):
    """Find inputs for which the cycle equations cannot be evaluated.

    Inputs:
        inputs: EngineInputs.
    Output:
        List of critical EngineWarning; empty when the cycle can be computed.
    Equations:
        Requires T0 > 0, r_p > 0, T4 > 0, m_dot_a > 0, V0 >= 0, 0 <= dP_b/P3 < 1,
        positive efficiencies and LHV, and with fuel mass eta_b*LHV > cp_h*T4
        (the denominator of the fuel-air ratio).
    """
    for name in _NUMERIC_INPUTS:
        value = getattr(inputs, name)
        if not isinstance(value, numbers.Real) or not math.isfinite(value):
            return [_invalid_input(f"Input {name} must be a finite number (got {value!r}).", "input_not_finite")]
    if inputs.gas_model not in GAS_MODELS:
        return [_invalid_input(f"Unknown gas model {inputs.gas_model!r}.", "input_gas_model")]

    errors = []
    for name in ("r_p", "T4", "m_dot_a", "eta_d", "eta_c", "eta_b", "eta_t", "eta_m", "eta_n", "LHV"):
        if getattr(inputs, name) <= 0.0:
            errors.append(_invalid_input(f"Input {name} must be positive.", "input_not_positive"))
    if inputs.V0 < 0.0:
        errors.append(_invalid_input("Flight speed cannot be negative.", "input_negative_speed"))
    if not 0.0 <= inputs.dp_b_frac < 1.0:
        errors.append(_invalid_input("Combustor loss fraction must be in [0, 1).", "input_combustor_loss"))
    T0, _ = ambient_conditions(inputs.altitude, inputs.delta_T_amb)
    if T0 <= 0.0:
        errors.append(_invalid_input("Ambient temperature must be above 0 K.", "input_ambient_temperature"))

    _, gas_hot = gas_properties(inputs.gas_model)
    if (
        not errors
        and inputs.include_fuel_mass
        and inputs.eta_b * inputs.LHV <= gas_hot.cp * inputs.T4  # eta_b*LHV <= cp_h*T4
    ):
        errors.append(_invalid_input("The fuel cannot release enough energy to reach T4.", "input_fuel_energy"))
    return errors


def check_input_ranges(inputs):
    """Flag computable inputs that fall outside the modeled ranges of SPEC 4.2.

    Inputs:
        inputs: EngineInputs.
    Output:
        List of caution EngineWarning.
    Equation: none.
    """
    return [
        EngineWarning(
            SEVERITY_CAUTION,
            f"{name} = {getattr(inputs, name):g} is outside the modeled range [{low:g}, {high:g}].",
            None,
            "input_out_of_range",
        )
        for name, (low, high) in INPUT_RANGES.items()
        if not low <= getattr(inputs, name) <= high
    ]


def check_operating_limits(T3, T4, P0, P5, f, thrust, s_gen, T_blade_limit):
    """Apply the operating-limit table of SPEC 7.

    Inputs:
        T3, T4: compressor exit and turbine inlet temperatures [K].
        P0, P5: ambient and nozzle inlet pressures [kPa].
        f: fuel-air ratio [-].
        thrust: net thrust [N].
        s_gen: dict of device name to entropy generation [kJ/(kg*K)], None if undefined.
        T_blade_limit: turbine blade temperature limit [K].
    Output:
        List of EngineWarning.
    Equations:
        T4 > T_limit; T4 >= T_limit - 50; T3 > 900; f > 0.068; P5 <= P0; T4 <= T3;
        s_gen < 0 (within tolerance); F < 0.
    """
    warnings = []
    if T4 > T_blade_limit:
        warnings.append(
            EngineWarning(
                SEVERITY_CRITICAL,
                f"Turbine overtemperature: T4 = {T4:.0f} K exceeds the {T_blade_limit:.0f} K blade limit.",
                "4",
                "turbine_overtemperature",
            )
        )
    elif T4 >= T_blade_limit - T_BLADE_CAUTION_MARGIN:
        warnings.append(
            EngineWarning(
                SEVERITY_CAUTION,
                f"T4 = {T4:.0f} K is within {T_BLADE_CAUTION_MARGIN:.0f} K of the blade limit.",
                "4",
                "turbine_near_limit",
            )
        )
    if T3 > T3_LIMIT:
        warnings.append(
            EngineWarning(
                SEVERITY_CAUTION,
                f"Compressor discharge T3 = {T3:.0f} K exceeds {T3_LIMIT:.0f} K.",
                "3",
                "compressor_discharge_hot",
            )
        )
    if f > F_STOICHIOMETRIC:
        warnings.append(
            EngineWarning(
                SEVERITY_CRITICAL,
                f"Fuel-air ratio f = {f:.4f} exceeds stoichiometric ({F_STOICHIOMETRIC}).",
                "4",
                "fuel_air_above_stoichiometric",
                physically_invalid=True,
            )
        )
    if P5 <= P0:
        warnings.append(
            EngineWarning(
                SEVERITY_CRITICAL,
                "P5 is at or below ambient pressure: no nozzle pressure ratio, so no thrust.",
                "5",
                "no_nozzle_pressure_ratio",
                physically_invalid=True,
            )
        )
    if T4 <= T3:
        warnings.append(
            EngineWarning(
                SEVERITY_CRITICAL,
                "T4 is at or below T3: the combustor would need to remove heat.",
                "4",
                "combustor_removes_heat",
                physically_invalid=True,
            )
        )
    for device, value in s_gen.items():
        if value is not None and value < -S_GEN_TOLERANCE:
            warnings.append(
                EngineWarning(
                    SEVERITY_CRITICAL,
                    f"Second-law violation in the {device}: s_gen = {value:.3e} kJ/(kg*K).",
                    _OUTLET_STATION[device],
                    "second_law_violation",
                    physically_invalid=True,
                )
            )
    if thrust < 0.0:
        warnings.append(EngineWarning(SEVERITY_CAUTION, "Engine is producing drag.", "6", "negative_thrust"))
    return warnings
