"""Calculations behind the part pages' demos and what-ifs (SPEC 15.3). Pure functions.

Every number comes from the thermo package: run_cycle for whole-engine results,
and the component functions (thermo.components) where a demo needs a single part,
such as the compressor at a few pump strokes or the nozzle partway through its
expansion. Nothing here adds physics; it only chooses inputs and reads results.
"""

from dataclasses import replace

from thermo import run_cycle
from thermo.atmosphere import ambient_conditions, density_scaled_mass_flow
from thermo.components import compressor, nozzle
from thermo.constants import INPUT_RANGES, R_AIR
from thermo.gas import gas_properties, specific_volume
from ui.operating import operating_inputs, spool_percent
from ui.plots import energy_flows

PUMP_STROKES = 6  # -, presses of the bike-pump button in the compressor demo
INLET_ALTITUDES = (0, 2000, 4000, 6000, 8000, 10000, 12000)  # m, the inlet demo's altitude steps
NOZZLE_POINTS = 41  # -, pressures sampled through the nozzle's expansion
NOZZLE_START = 0.02  # -, first sampled pressure drop as a fraction of (P5 - P0); at P5 the gas is still
WHAT_IF_POINTS = 15  # -, points on the Engineer efficiency what-if curve
WHAT_IF_RANGES = {"LHV": (40000.0, 46000.0)}  # kJ/kg, the fuel line's what-if range (it has no efficiency)
PERCENT = 100.0
N_PER_KN = 1000.0


def inlet_demo(design, altitude):
    """Thinner air higher up (SPEC 14.3 big idea 8): ambient state and the air the engine takes in.

    Inputs:
        design: EngineInputs (its air flow is the sea-level value).
        altitude: altitude [m].
    Output:
        dict: T0 [K], P0 [kPa], rho [kg/m^3], m_dot [kg/s] for an engine that swallows
        a fixed volume of air (density-scaled air flow), and fraction of the
        sea-level air flow [-].
    """
    T0, P0 = ambient_conditions(altitude)
    rho = 1.0 / specific_volume(T0, P0, R_AIR)
    m_dot = density_scaled_mass_flow(design.m_dot_a, T0, P0)
    return {"T0": T0, "P0": P0, "rho": rho, "m_dot": m_dot, "fraction": m_dot / design.m_dot_a}


def pump_pressure_ratios(design, strokes=PUMP_STROKES):
    """Return the pressure ratio after 0..strokes presses: from 1 (no squeeze) to the design r_p."""
    return [1.0 + (design.r_p - 1.0) * press / strokes for press in range(strokes + 1)]


def compressor_demo(design, presses, strokes=PUMP_STROKES):
    """The Squeezer pumped `presses` times (SPEC 15.3): air in and out of the compressor at sea level.

    Inputs:
        design: EngineInputs (its eta_c and gas model are used).
        presses: number of presses, 0..strokes.
    Output:
        dict: r_p [-], T_in, T_out [K], P_in, P_out [kPa] from thermo.components.compressor.
    """
    presses = min(max(int(presses), 0), strokes)
    r_p = pump_pressure_ratios(design, strokes)[presses]
    T2, P2 = ambient_conditions(0.0)
    cold, _ = gas_properties(design.gas_model)
    outlet = compressor(T2, P2, r_p, design.eta_c, cold)
    return {"r_p": r_p, "T_in": T2, "T_out": outlet.T3, "P_in": P2, "P_out": outlet.P3}


def engine_at(design, throttle):
    """Return the steady CycleResult at a throttle setting [%]."""
    return run_cycle(operating_inputs(design, throttle))


def combustor_demo(design, throttle, reference_fuel):
    """More fuel, hotter fire (SPEC 15.3): T4, fuel flow and the flame size at a throttle setting.

    Inputs:
        design: EngineInputs at full throttle.
        throttle: fuel lever [%].
        reference_fuel: fuel flow giving the largest flame [kg/s] (engine_diagram.glow_reference).
    Output:
        dict: T_in (T3), T_out (T4) [K], m_dot_f [kg/s], flame [0-1].
    """
    result = engine_at(design, throttle)
    flame = min(max(result.m_dot_f / reference_fuel, 0.0), 1.0) if reference_fuel else 0.0
    return {"T_in": result.stations["3"].T, "T_out": result.stations["4"].T, "m_dot_f": result.m_dot_f,
            "flame": flame}


def turbine_demo(design, throttle):
    """Hotter gas, more turbine power, faster spin (SPEC 15.3).

    The model has no rotor speed; the spin shown is the spool level of the operating
    schedule (air flow as a % of design), which rises with T4.
    Output:
        dict: T4 [K], turbine_power [kW], compressor_power [kW], spool [%].
    """
    result = engine_at(design, throttle)
    return {"T4": result.stations["4"].T, "turbine_power": result.performance.turbine_power,
            "compressor_power": result.performance.compressor_power, "spool": spool_percent(design, throttle)}


def nozzle_profile(design, throttle=PERCENT):
    """Gas speed and passage size through the nozzle's narrowing part (SPEC 15.3, 14.3 lesson 2).

    The nozzle expands the gas from P5 to P0. At each intermediate pressure the gas
    state and speed come from thermo.components.nozzle (with that pressure as the
    exit), and the flow area from continuity, A = m_dot*v/V. Only the part where the
    area still shrinks is returned: past the narrowest point the gas is faster than
    sound and the passage widens again, which this demo does not show.

    Output:
        dict: pressure [kPa], speed [m/s], area [fraction of the first area], and
        throat (True when the narrowest point is inside the nozzle). Lists are empty
        when the nozzle does not expand (P5 <= P0).
    """
    result = engine_at(design, throttle)
    T5, P5, P0 = result.stations["5"].T, result.stations["5"].P, result.stations["0"].P
    _, hot = gas_properties(design.gas_model)
    if P5 <= P0:
        return {"pressure": [], "speed": [], "area": [], "throat": False}
    mass = result.m_dot_out
    pressures, speeds, areas = [], [], []
    for index in range(NOZZLE_POINTS):
        fraction = NOZZLE_START + (1.0 - NOZZLE_START) * index / (NOZZLE_POINTS - 1)
        P = P5 - fraction * (P5 - P0)
        exit_state = nozzle(T5, P5, P, design.eta_n, hot)
        if exit_state.V6 <= 0.0:
            continue
        area = mass * specific_volume(exit_state.T6, P, R_AIR) / exit_state.V6  # A = m_dot*v/V
        if areas and area > areas[-1]:  # the passage would widen from here on
            return {"pressure": pressures, "speed": speeds, "area": [a / areas[0] for a in areas], "throat": True}
        pressures.append(P)
        speeds.append(exit_state.V6)
        areas.append(area)
    return {"pressure": pressures, "speed": speeds, "area": [a / areas[0] for a in areas], "throat": False}


def shaft_demo(design, throttle):
    """The shaft carries the turbine's power to the compressor (SPEC 14.3 big idea 6).

    Output:
        dict: turbine_power, compressor_power, shaft_loss [kW], spool [%].
    """
    result = engine_at(design, throttle)
    flows = energy_flows(result)
    return {"turbine_power": result.performance.turbine_power, "compressor_power": result.performance.compressor_power,
            "shaft_loss": flows["shaft_loss"], "spool": spool_percent(design, throttle)}


def fuel_demo(design, throttle):
    """Fuel is stored energy, and it changes form (SPEC 14.3 big ideas 4, 5 and 9).

    Output:
        dict: m_dot_f [kg/s], fuel_power [kW], and the shares [-] of the fuel's energy
        that leave as fast-moving air (jet kinetic energy), as exhaust heat, and as
        other losses (unburned fuel and shaft friction), from the energy split of
        ui.plots.energy_flows, which closes exactly.
    """
    result = engine_at(design, throttle)
    flows = energy_flows(result)
    fuel = flows["fuel"]
    if not fuel or fuel <= 0.0:
        return {"m_dot_f": result.m_dot_f, "fuel_power": 0.0, "jet": 0.0, "heat": 0.0, "other": 0.0}
    return {
        "m_dot_f": result.m_dot_f,
        "fuel_power": fuel,
        "jet": flows["jet_kinetic"] / fuel,
        "heat": flows["exhaust_heat"] / fuel,
        "other": (flows["combustion_loss"] + flows["shaft_loss"]) / fuel,
    }


def efficiency_range(field):
    """Return the (low, high) what-if range of an input: thermo INPUT_RANGES, else WHAT_IF_RANGES."""
    return INPUT_RANGES[field] if field in INPUT_RANGES else WHAT_IF_RANGES[field]


def what_if(design, throttle, field, value):
    """Return the engine with one input changed (the Engineer efficiency slider, SPEC 15.3).

    Output:
        dict: thrust [kN], tsfc [g/(kN*s)] and the CycleResult, at the throttle setting.
    """
    result = engine_at(replace(design, **{field: value}), throttle)
    return {"thrust": result.performance.thrust / N_PER_KN, "tsfc": result.performance.tsfc_g_per_kN_s,
            "result": result}


def what_if_curve(design, throttle, field, points=WHAT_IF_POINTS):
    """Return thrust and TSFC across an input's whole range: {"value", "thrust", "tsfc"} lists."""
    low, high = efficiency_range(field)
    values = [low + (high - low) * index / (points - 1) for index in range(points)]
    rows = [what_if(design, throttle, field, value) for value in values]
    return {"value": values, "thrust": [row["thrust"] for row in rows], "tsfc": [row["tsfc"] for row in rows]}
