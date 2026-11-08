"""Steady turbojet cycle: chains the components into run_cycle() (SPEC 4).

Modeling assumptions (SPEC 4.1):
 1. Steady-state, steady-flow operation of every component (SSSF).
 2. Air and combustion products are ideal gases.
 3. Default cold-air standard: cp = 1.005 kJ/(kg*K), k = 1.4, R = 0.287 kJ/(kg*K).
 4. Optional two-gas model: the hot section (combustor exit through nozzle) uses
    cp = 1.148 kJ/(kg*K), k = 1.333, R = 0.287 kJ/(kg*K).
 5. Kinetic energy is negligible except at the engine inlet and nozzle exit.
 6. Potential energy changes are negligible.
 7. Every component except the combustor is adiabatic; combustion is modeled as
    heat addition from fuel with lower heating value LHV and efficiency eta_b.
 8. The combustor has an optional fractional total-pressure loss (default 0).
 9. Turbine power exactly drives the compressor, with mechanical efficiency eta_m.
10. The nozzle expands fully to ambient pressure (no pressure thrust).
11. Fuel mass addition is included by default (include_fuel_mass).
12. Ambient conditions come from the International Standard Atmosphere.

Approved clarifications of the spec:
 - Entropy uses R_s = cp*(k-1)/k in its pressure term (see thermo/gas.py).
 - The whole-engine energy balance includes shaft loss (see thermo/performance.py).
 - scale_mass_flow_with_density optionally scales m_dot_a with ambient density.
 - In the two-gas model, entropy is accumulated station by station, using hot-gas
   properties from the combustor onward, so the T-s curve stays continuous.

Stations (SPEC 4.4): 0 ambient freestream, 2 compressor inlet, 3 compressor exit,
4 turbine inlet, 5 turbine exit / nozzle inlet, 6 nozzle exit.
"""

import math
from dataclasses import dataclass

from thermo.atmosphere import ambient_conditions, density_scaled_mass_flow
from thermo.checks import (
    SEVERITY_CRITICAL,
    EngineWarning,
    check_input_errors,
    check_input_ranges,
    check_operating_limits,
)
from thermo.components import combustor, compressor, diffuser, nozzle, turbine
from thermo.constants import (
    DEFAULT_ALTITUDE,
    DEFAULT_DELTA_T_AMB,
    DEFAULT_DP_B_FRAC,
    DEFAULT_ETA_B,
    DEFAULT_ETA_C,
    DEFAULT_ETA_D,
    DEFAULT_ETA_M,
    DEFAULT_ETA_N,
    DEFAULT_ETA_T,
    DEFAULT_M_DOT_A,
    DEFAULT_R_P,
    DEFAULT_T4,
    DEFAULT_V0,
    GAS_MODEL_COLD_AIR,
    LHV_JET_A,
    PATH_POINTS,
    T_BLADE_LIMIT_DEFAULT,
)
from thermo.gas import (
    ProcessPath,
    Station,
    empty_path,
    entropy_change,
    gas_properties,
    heating_path,
    polytropic_path,
    specific_volume,
)
from thermo.performance import BalanceResiduals, Performance, compute_balances, compute_performance

STATION_IDS = ("0", "2", "3", "4", "5", "6")
IDEAL_POINT_IDS = ("3s", "5s", "6s")
COMPONENT_NAMES = ("diffuser", "compressor", "combustor", "turbine", "nozzle")


@dataclass(frozen=True)
class EngineInputs:
    """All inputs to one steady-state cycle calculation (SPEC 4.2)."""

    altitude: float = DEFAULT_ALTITUDE  # m, geometric altitude
    delta_T_amb: float = DEFAULT_DELTA_T_AMB  # K, hot/cold-day offset
    V0: float = DEFAULT_V0  # m/s, flight speed
    m_dot_a: float = DEFAULT_M_DOT_A  # kg/s, air mass flow rate
    r_p: float = DEFAULT_R_P  # -, compressor pressure ratio
    T4: float = DEFAULT_T4  # K, turbine inlet temperature
    eta_d: float = DEFAULT_ETA_D  # -, diffuser isentropic efficiency
    eta_c: float = DEFAULT_ETA_C  # -, compressor isentropic efficiency
    eta_b: float = DEFAULT_ETA_B  # -, combustion efficiency
    dp_b_frac: float = DEFAULT_DP_B_FRAC  # -, combustor pressure loss fraction dP_b/P3
    eta_t: float = DEFAULT_ETA_T  # -, turbine isentropic efficiency
    eta_m: float = DEFAULT_ETA_M  # -, mechanical efficiency
    eta_n: float = DEFAULT_ETA_N  # -, nozzle efficiency
    LHV: float = LHV_JET_A  # kJ/kg, fuel lower heating value
    gas_model: str = GAS_MODEL_COLD_AIR  # "cold_air" or "two_gas"
    include_fuel_mass: bool = True  # bool, add fuel to the hot-section mass flow
    T_blade_limit: float = T_BLADE_LIMIT_DEFAULT  # K, turbine blade temperature limit
    scale_mass_flow_with_density: bool = False  # bool, treat m_dot_a as a sea-level value


@dataclass(frozen=True)
class IdealPoint:
    """Ideal isentropic comparison state: T [K], P [kPa], s [kJ/(kg*K)], v [m^3/kg]."""

    T: float
    P: float
    s: float
    v: float


@dataclass(frozen=True)
class ComponentSummary:
    """Energy transfer and second-law performance of one device.

    Fields:
        work: compressor input or turbine output [kJ/kg air]; 0 for other devices.
        heat: heat added [kJ/kg air]; 0 for adiabatic devices.
        power: work rate [kW].
        heat_rate: heat addition rate [kW].
        efficiency: the device's efficiency [-].
        s_gen: entropy generation [kJ/(kg*K)]; None for the combustor or when undefined.
    """

    work: float
    heat: float
    power: float
    heat_rate: float
    efficiency: float
    s_gen: float | None


@dataclass(frozen=True, eq=False)
class CycleResult:
    """Complete result of run_cycle (SPEC 4.8).

    Fields:
        inputs: the EngineInputs used.
        valid: False if any warning marks the operating point as non-physical.
        stations: dict of Station keyed by STATION_IDS.
        ideal_points: dict of IdealPoint keyed by IDEAL_POINT_IDS.
        f: fuel-air ratio [-].
        m_dot_a, m_dot_f, m_dot_out: air, fuel and exit mass flows [kg/s].
        w_c, w_t, q_in: compressor work, turbine work, heat added [kJ/kg air].
        components: dict of ComponentSummary keyed by COMPONENT_NAMES.
        performance: Performance.
        balances: BalanceResiduals.
        paths: dict of ProcessPath keyed by COMPONENT_NAMES.
        warnings: list of EngineWarning.
    """

    inputs: EngineInputs
    valid: bool
    stations: dict[str, Station]
    ideal_points: dict[str, IdealPoint]
    f: float
    m_dot_a: float
    m_dot_f: float
    m_dot_out: float
    w_c: float
    w_t: float
    q_in: float
    components: dict[str, ComponentSummary]
    performance: Performance
    balances: BalanceResiduals
    paths: dict[str, ProcessPath]
    warnings: list[EngineWarning]


def _none_if_nan(value):
    """Convert NaN to None for quantities reported as undefined.

    Inputs:
        value: number.
    Output:
        value, or None if it is NaN.
    Equation: none.
    """
    return None if math.isnan(value) else value


def _ideal_point(T_ref, P_ref, s_ref, T, P, gas):
    """Return the isentropic comparison state reached from a reference state.

    Inputs:
        T_ref [K], P_ref [kPa], s_ref [kJ/(kg*K)]: the reference state.
        T [K], P [kPa]: the ideal state.
        gas: GasProperties.
    Output:
        IdealPoint.
    Equations:
        s = s_ref + cp*ln(T/T_ref) - R_s*ln(P/P_ref); v = R*T/P.
    """
    s = s_ref + entropy_change(T_ref, P_ref, T, P, gas)  # s = s_ref + ds
    return IdealPoint(T=T, P=P, s=s, v=specific_volume(T, P, gas.R))  # v = R*T/P


def _undefined_result(inputs, warnings):
    """Build the result for inputs that the cycle equations cannot evaluate.

    Inputs:
        inputs: EngineInputs.
        warnings: list of EngineWarning explaining why.
    Output:
        CycleResult with NaN states, empty paths and valid = False.
    Equation: none.
    """
    nan = math.nan
    undefined_station = Station(T=nan, P=nan, s=nan, v=nan, V=nan, m_dot=nan)
    undefined_point = IdealPoint(T=nan, P=nan, s=nan, v=nan)
    undefined_component = ComponentSummary(work=nan, heat=nan, power=nan, heat_rate=nan, efficiency=nan, s_gen=None)
    return CycleResult(
        inputs=inputs,
        valid=False,
        stations={key: undefined_station for key in STATION_IDS},
        ideal_points={key: undefined_point for key in IDEAL_POINT_IDS},
        f=nan,
        m_dot_a=nan,
        m_dot_f=nan,
        m_dot_out=nan,
        w_c=nan,
        w_t=nan,
        q_in=nan,
        components={name: undefined_component for name in COMPONENT_NAMES},
        performance=Performance.undefined(),
        balances=BalanceResiduals.undefined(),
        paths={name: empty_path() for name in COMPONENT_NAMES},
        warnings=list(warnings),
    )


def run_cycle(inputs):
    """Solve one steady operating point of the turbojet.

    This is a pure function: it has no side effects and returns the same result for
    the same inputs. Invalid operating points return warnings and never raise.

    Inputs:
        inputs: EngineInputs (units in its field comments).
    Output:
        CycleResult (T [K], P [kPa], s [kJ/(kg*K)], v [m^3/kg], V [m/s], m_dot [kg/s],
        specific energy [kJ/kg air], power [kW], thrust [N]).
    Equations:
        Chains the device equations of SPEC 4.5 in flow order (see
        thermo/components.py), with m_dot_f = f*m_dot_a and
        s_gen = s_out - s_in for each adiabatic device.
    """
    input_errors = check_input_errors(inputs)
    if input_errors:
        return _undefined_result(inputs, input_errors)

    gas_cold, gas_hot = gas_properties(inputs.gas_model)
    T0, P0 = ambient_conditions(inputs.altitude, inputs.delta_T_amb)
    m_dot_a = inputs.m_dot_a
    if inputs.scale_mass_flow_with_density:
        m_dot_a = density_scaled_mass_flow(inputs.m_dot_a, T0, P0)  # m_dot = m_dot_SL*(rho0/rho_SL)

    # Chain the devices in flow order.
    diffuser_out = diffuser(T0, P0, inputs.V0, inputs.eta_d, gas_cold)
    compressor_out = compressor(diffuser_out.T2, diffuser_out.P2, inputs.r_p, inputs.eta_c, gas_cold)
    combustor_out = combustor(
        compressor_out.T3,
        compressor_out.P3,
        inputs.T4,
        inputs.eta_b,
        inputs.dp_b_frac,
        inputs.LHV,
        gas_cold,
        gas_hot,
        inputs.include_fuel_mass,
    )
    if combustor_out.mass_ratio <= 0.0:  # f <= -1 has no physical meaning and would divide by zero
        return _undefined_result(
            inputs,
            [
                EngineWarning(
                    SEVERITY_CRITICAL,
                    "The combustor energy balance has no physical solution for these inputs.",
                    "4",
                    "combustor_no_solution",
                    physically_invalid=True,
                )
            ],
        )
    turbine_out = turbine(
        combustor_out.T4,
        combustor_out.P4,
        compressor_out.w_c,
        combustor_out.mass_ratio,
        inputs.eta_t,
        inputs.eta_m,
        gas_hot,
    )
    nozzle_out = nozzle(turbine_out.T5, turbine_out.P5, P0, inputs.eta_n, gas_hot)

    T2, P2 = diffuser_out.T2, diffuser_out.P2
    T3, P3 = compressor_out.T3, compressor_out.P3
    T4, P4 = combustor_out.T4, combustor_out.P4
    T5, P5 = turbine_out.T5, turbine_out.P5
    T6, P6 = nozzle_out.T6, nozzle_out.P6
    f = combustor_out.f

    m_dot_f = f * m_dot_a  # m_dot_f = f*m_dot_a
    m_dot_out = m_dot_a + m_dot_f if inputs.include_fuel_mass else m_dot_a  # m_dot_out = m_dot_a + m_dot_f

    # Entropy relative to ambient, accumulated from station to station.
    # s_gen = s_out - s_in for adiabatic devices, which is the change computed here.
    s_gen_diffuser = entropy_change(T0, P0, T2, P2, gas_cold)  # ds across the diffuser
    s_gen_compressor = entropy_change(T2, P2, T3, P3, gas_cold)  # ds across the compressor
    ds_combustor = entropy_change(T3, P3, T4, P4, gas_hot)  # ds with heat addition; not an s_gen
    s_gen_turbine = entropy_change(T4, P4, T5, P5, gas_hot)  # ds across the turbine
    ds_nozzle = entropy_change(T5, P5, T6, P6, gas_hot)  # ds across the nozzle

    s0 = 0.0  # s - s0 = 0 at the ambient reference state
    s2 = s0 + s_gen_diffuser  # s2 = s0 + ds_02
    s3 = s2 + s_gen_compressor  # s3 = s2 + ds_23
    s4 = s3 + ds_combustor  # s4 = s3 + ds_34
    s5 = s4 + s_gen_turbine  # s5 = s4 + ds_45
    s6 = s5 + ds_nozzle  # s6 = s5 + ds_56

    # With no expansion, (T5, P0) is not reached by a real process, so the nozzle has no s_gen.
    s_gen_nozzle = ds_nozzle if nozzle_out.expands else math.nan

    stations = {
        "0": Station(T0, P0, s0, specific_volume(T0, P0, gas_cold.R), inputs.V0, m_dot_a),
        "2": Station(T2, P2, s2, specific_volume(T2, P2, gas_cold.R), 0.0, m_dot_a),
        "3": Station(T3, P3, s3, specific_volume(T3, P3, gas_cold.R), 0.0, m_dot_a),
        "4": Station(T4, P4, s4, specific_volume(T4, P4, gas_hot.R), 0.0, m_dot_out),
        "5": Station(T5, P5, s5, specific_volume(T5, P5, gas_hot.R), 0.0, m_dot_out),
        "6": Station(T6, P6, s6, specific_volume(T6, P6, gas_hot.R), nozzle_out.V6, m_dot_out),
    }

    undefined_point = IdealPoint(T=math.nan, P=math.nan, s=math.nan, v=math.nan)
    ideal_points = {
        "3s": _ideal_point(T2, P2, s2, compressor_out.T3s, P3, gas_cold),
        "5s": _ideal_point(T4, P4, s4, turbine_out.T5s, P5, gas_hot),
        "6s": _ideal_point(T5, P5, s5, nozzle_out.T6s, P6, gas_hot) if nozzle_out.expands else undefined_point,
    }

    performance = compute_performance(
        m_dot_a,
        combustor_out.mass_ratio,
        f,
        inputs.V0,
        nozzle_out.V6,
        inputs.eta_b,
        inputs.LHV,
        compressor_out.w_c,
        turbine_out.w_t,
    )
    balances = compute_balances(
        stations,
        m_dot_f,
        f,
        compressor_out.w_c,
        turbine_out.w_t,
        combustor_out.q_in,
        inputs.eta_b,
        inputs.eta_m,
        inputs.LHV,
        inputs.include_fuel_mass,
        gas_cold,
        gas_hot,
    )

    s_gen = {
        "diffuser": _none_if_nan(s_gen_diffuser),
        "compressor": _none_if_nan(s_gen_compressor),
        "turbine": _none_if_nan(s_gen_turbine),
        "nozzle": _none_if_nan(s_gen_nozzle),
    }
    components = {
        "diffuser": ComponentSummary(0.0, 0.0, 0.0, 0.0, inputs.eta_d, s_gen["diffuser"]),
        "compressor": ComponentSummary(
            compressor_out.w_c, 0.0, performance.compressor_power, 0.0, inputs.eta_c, s_gen["compressor"]
        ),
        "combustor": ComponentSummary(
            0.0, combustor_out.q_in, 0.0, m_dot_a * combustor_out.q_in, inputs.eta_b, None
        ),  # Q_dot = m_dot_a*q_in
        "turbine": ComponentSummary(
            turbine_out.w_t, 0.0, performance.turbine_power, 0.0, inputs.eta_t, s_gen["turbine"]
        ),
        "nozzle": ComponentSummary(0.0, 0.0, 0.0, 0.0, inputs.eta_n, s_gen["nozzle"]),
    }

    paths = {
        "diffuser": polytropic_path(T0, P0, T2, P2, s0, gas_cold, PATH_POINTS),
        "compressor": polytropic_path(T2, P2, T3, P3, s2, gas_cold, PATH_POINTS),
        "combustor": heating_path(T3, P3, T4, P4, s3, gas_hot, PATH_POINTS),
        "turbine": polytropic_path(T4, P4, T5, P5, s4, gas_hot, PATH_POINTS),
        "nozzle": polytropic_path(T5, P5, T6, P6, s5, gas_hot, PATH_POINTS) if nozzle_out.expands else empty_path(),
    }

    warnings = check_input_ranges(inputs) + check_operating_limits(
        T3, T4, P0, P5, f, performance.thrust, s_gen, inputs.T_blade_limit
    )

    return CycleResult(
        inputs=inputs,
        valid=not any(warning.physically_invalid for warning in warnings),
        stations=stations,
        ideal_points=ideal_points,
        f=f,
        m_dot_a=m_dot_a,
        m_dot_f=m_dot_f,
        m_dot_out=m_dot_out,
        w_c=compressor_out.w_c,
        w_t=turbine_out.w_t,
        q_in=combustor_out.q_in,
        components=components,
        performance=performance,
        balances=balances,
        paths=paths,
        warnings=warnings,
    )
