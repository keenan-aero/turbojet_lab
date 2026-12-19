"""Engine performance tables for Test Flight (SPEC 17.4). Pure functions.

The browser flies an engine 60 times a second and cannot call run_cycle, so Python
tabulates the engine once and the browser interpolates. Everything here comes from
run_cycle; thermo/ is unchanged.

Axes:
    power p [-]: the spool state, p = (T4 - T4_idle)/(T4_max - T4_idle). In steady running
        it equals the throttle; during a spool-up the SPEC 5 lag moves along it.
    altitude h [m]: 0 to 11 km. Above 11 km the standard temperature is constant and the
        cycle depends on pressure only through ratios, so every per-kilogram value stays
        the same; only the air density keeps falling, and that is computed exactly.
    flight speed V [m/s]: spaced evenly in V^2, because ram effects follow V^2/2.

What is tabulated: not thrust, whose interpolation error would be about 5 % between
altitudes, but the smooth quantities behind it:
    f: fuel-air ratio [-];
    X: the jet term V6^2 [m^2/s^2], continued below zero where P5 < P0 (no jet there).
Then
    m_dot = m_dot_design * spool * (rho_02/rho_0) * (rho_0/rho_SL)
    thrust = m_dot*((1 + f)*sqrt(max(X, 0)) - V); fuel flow = f*m_dot.
rho_02 = P_02/(R*T_02) is the stagnation density at the compressor face, from run_cycle's
own station 2, so the ram compression at speed is counted. At V = 0 it is the ambient
density, which is the scaling Fly the Engine uses (thermo.atmosphere).

Limits: subsonic, no inlet shocks, pressure ratio and efficiencies fixed at every flight
condition, and no compressor map, so no engine stall or surge.
"""

import math
import random
from dataclasses import dataclass, replace

from thermo import run_cycle
from thermo.atmosphere import ambient_conditions
from thermo.constants import (
    ISA_RHO_SEA_LEVEL,
    ISA_TROPOPAUSE_ALTITUDE,
    J_PER_KJ,
    R_AIR,
    SPOOL_MAX_FRACTION,
    SPOOL_MIN_FRACTION,
    T3_LIMIT,
    T4_IDLE,
    T_BLADE_CAUTION_MARGIN,
)
from thermo.dynamics import commanded_T4, spool_fraction
from thermo.gas import gas_properties

ALTITUDE_MAX = 15000.0  # m, top of the flight envelope
SPEED_MAX = 300.0  # m/s, beyond Mach 0.85 at sea level (289 m/s)
MACH_MAX = 0.85  # -, validity limit: above it inlet shocks and drag rise matter
GRIDS = ((21, 12, 9), (41, 12, 17), (61, 23, 17))  # (power, altitude, speed) points, coarse to fine
DETAIL_GRID = (11, 12, 5)  # coarser grid for the values that are only displayed
ACCURACY = 0.005  # -, required agreement with run_cycle (SPEC 17.4)
ACCURACY_TARGET = 0.8 * ACCURACY  # a grid is accepted with some margin
MEANINGFUL_THRUST = 0.1  # -, share of static thrust above which the error is relative to the thrust itself
TYPICAL_F = 0.01  # -, order of a fuel-air ratio: the fuel error scale of an engine that barely burns
CHECK_POINTS = 120  # random points checked when a table is built
CHECK_SEED = 310
JET_TERM_MIN = -4.0e5  # m^2/s^2, floor of X (a deeply negative jet term only means "no jet")
DETAIL_FIELDS = ("T2", "T3", "T5", "T6", "s2", "s3", "s4", "s5", "s6")  # entropies relative to the ambient air


@dataclass(frozen=True)
class FlightPoint:
    """The engine at one flight condition.

    Fields:
        thrust [N]; m_dot_a, m_dot_f [kg/s]; T4 [K]; f [-]; jet: False when P5 <= P0.
    """

    thrust: float
    m_dot_a: float
    m_dot_f: float
    T4: float
    f: float
    jet: bool


def flight_inputs(design, power, altitude, speed):
    """Return the run_cycle inputs of an engine design at a flight condition.

    The flight replaces the design's altitude, speed and hot-day offset (standard day)
    and its density option: the air flow follows the stagnation density at the
    compressor face instead (air_flow), so density is never counted twice.
    """
    T4 = commanded_T4(power, design.T4)
    return replace(design, T4=T4, m_dot_a=design.m_dot_a * spool_fraction(T4, design.T4), altitude=altitude, V0=speed,
                   delta_T_amb=0.0, scale_mass_flow_with_density=False)


def run_at(design, power, altitude, speed):
    """Run the cycle at a flight condition with the ram-compressed air flow (the reference).

    Output:
        CycleResult at m_dot = m_dot_design*spool*rho_02/rho_SL.
    """
    inputs = flight_inputs(design, power, altitude, speed)
    face = run_cycle(inputs).stations["2"]  # station 2 does not depend on the air flow
    density = face.P / (R_AIR * face.T)  # rho_02 = P_02/(R*T_02)
    return run_cycle(replace(inputs, m_dot_a=inputs.m_dot_a * density / ISA_RHO_SEA_LEVEL))


def jet_term(result):
    """Return X = V6^2 [m^2/s^2], continued smoothly below zero where the nozzle has no pressure ratio.

    Equation (P5 <= P0): X = 2*cp_h*1000*eta_n*T5*(1 - (P0/P5)^((k_h - 1)/k_h)), the nozzle
    equation of SPEC 4.5 before its "no expansion" cut-off.
    """
    V6 = result.stations["6"].V
    if V6 > 0.0:
        return V6 * V6
    _, gas = gas_properties(result.inputs.gas_model)
    inlet, ambient = result.stations["5"], result.stations["0"]
    if not (inlet.P > 0.0 and inlet.T > 0.0):
        return JET_TERM_MIN
    ratio = (ambient.P / inlet.P) ** ((gas.k - 1.0) / gas.k)  # (P0/P5)^((k_h - 1)/k_h)
    X = 2.0 * gas.cp * J_PER_KJ * result.inputs.eta_n * inlet.T * (1.0 - ratio)
    return max(X, JET_TERM_MIN)


def _cell(position, count):
    """Return (lower index, weight of the upper node) on an evenly spaced axis."""
    position = min(max(position, 0.0), count - 1.0)
    low = min(int(position), count - 2)
    return low, position - low


def _interpolate(values, shape, cells):
    """Trilinear interpolation in a flat (power, altitude, speed) list."""
    (i, a), (j, b), (k, c) = cells
    _, altitudes, speeds = shape
    total = 0.0
    for di, wa in ((0, 1.0 - a), (1, a)):
        for dj, wb in ((0, 1.0 - b), (1, b)):
            base = ((i + di) * altitudes + j + dj) * speeds + k
            total += wa * wb * ((1.0 - c) * values[base] + c * values[base + 1])
    return total


def _cells(shape, power, altitude, speed):
    """Return the interpolation cells of a flight condition; the speed axis is even in V^2."""
    powers, altitudes, speeds = shape
    return (_cell(power * (powers - 1), powers),
            _cell(altitude / ISA_TROPOPAUSE_ALTITUDE * (altitudes - 1), altitudes),
            _cell((speed / SPEED_MAX) ** 2 * (speeds - 1), speeds))


@dataclass(frozen=True, eq=False)
class FlightTable:
    """One engine's table.

    Fields:
        design: the EngineInputs tabulated (design air flow, maximum T4).
        tau: spool time constant [s].
        shape: (power, altitude, speed) points; f, jet: flat lists in that order.
        ram: rho_02/rho_0 [-], flat (altitude, speed).
        detail_shape, detail: the display values by field name (DETAIL_FIELDS), or {} if not built.
        static_thrust: full-throttle thrust at sea level and rest [N].
        error: largest error found against run_cycle (see measured_error).
    """

    design: object
    tau: float
    shape: tuple
    f: list
    jet: list
    ram: list
    detail_shape: tuple
    detail: dict
    static_thrust: float
    error: float

    def air_flow(self, power, altitude, speed):
        """Return m_dot_a [kg/s] = m_dot_design*spool*(rho_02/rho_0)*(rho_0/rho_SL)."""
        _, (j, b), (k, c) = _cells(self.shape, power, altitude, speed)
        speeds = self.shape[2]
        low, high = j * speeds + k, (j + 1) * speeds + k
        ram = ((1.0 - b) * ((1.0 - c) * self.ram[low] + c * self.ram[low + 1])
               + b * ((1.0 - c) * self.ram[high] + c * self.ram[high + 1]))
        T0, P0 = ambient_conditions(altitude)
        T4 = commanded_T4(power, self.design.T4)
        return self.design.m_dot_a * spool_fraction(T4, self.design.T4) * ram * P0 / (R_AIR * T0) / ISA_RHO_SEA_LEVEL

    def at(self, power, altitude, speed):
        """Return the FlightPoint at a flight condition, by interpolation."""
        cells = _cells(self.shape, power, altitude, speed)
        f = _interpolate(self.f, self.shape, cells)
        X = _interpolate(self.jet, self.shape, cells)
        m_dot_a = self.air_flow(power, altitude, speed)
        exit_mass = 1.0 + f if self.design.include_fuel_mass else 1.0
        thrust = m_dot_a * (exit_mass * math.sqrt(max(X, 0.0)) - speed)  # F = m_dot*((1 + f)*V6 - V0)
        return FlightPoint(thrust, m_dot_a, f * m_dot_a, commanded_T4(power, self.design.T4), f, X > 0.0)

    def detail_at(self, power, altitude, speed):
        """Return the display values (DETAIL_FIELDS) at a flight condition."""
        cells = _cells(self.detail_shape, power, altitude, speed)
        return {name: _interpolate(values, self.detail_shape, cells) for name, values in self.detail.items()}


def _nodes(shape):
    """Yield (power, altitude, speed) of every grid point in storage order."""
    powers, altitudes, speeds = shape
    for i in range(powers):
        for j in range(altitudes):
            for k in range(speeds):
                yield (i / (powers - 1), ISA_TROPOPAUSE_ALTITUDE * j / (altitudes - 1),
                       SPEED_MAX * math.sqrt(k / (speeds - 1)))


def _ram_ratio(result):
    """Return rho_02/rho_0 from the cycle's own stations 0 and 2 (the same gas constant cancels)."""
    ambient, face = result.stations["0"], result.stations["2"]
    return (face.P / face.T) / (ambient.P / ambient.T)


def _build_detail(design, shape):
    """Tabulate the values that are only displayed: station temperatures and entropies above ambient."""
    rows = {name: [] for name in DETAIL_FIELDS}
    for node in _nodes(shape):
        stations = run_cycle(flight_inputs(design, *node)).stations
        for name in DETAIL_FIELDS:
            station = stations[name[1]]
            value = station.T if name[0] == "T" else station.s - stations["0"].s
            rows[name].append(value if math.isfinite(value) else 0.0)
    return rows


def measured_error(table, count=CHECK_POINTS, seed=CHECK_SEED):
    """Return the table's largest error against run_cycle at random flight conditions [-].

    Thrust and fuel flow errors are relative to run_cycle where the thrust is at least
    MEANINGFUL_THRUST of the static thrust. Below that thrust passes through zero, where a
    relative error means nothing, so they are relative to the static full-throttle values
    (for an engine with no static thrust: to the ram drag m_dot*V at the top speed).
    """
    draw = random.Random(seed)
    static = run_at(table.design, 1.0, 0.0, 0.0)
    thrust_scale = table.static_thrust or table.design.m_dot_a * SPEED_MAX
    fuel_scale = max(static.m_dot_f, TYPICAL_F * table.design.m_dot_a)
    worst = 0.0
    for _ in range(count):
        node = (draw.random(), draw.uniform(0.0, ALTITUDE_MAX), draw.uniform(0.0, SPEED_MAX))
        exact, point = run_at(table.design, *node), table.at(*node)
        thrust = exact.performance.thrust
        if not math.isfinite(thrust):
            continue
        meaningful = thrust >= MEANINGFUL_THRUST * thrust_scale
        worst = max(worst, abs(point.thrust - thrust) / (thrust if meaningful else thrust_scale),
                    abs(point.m_dot_f - exact.m_dot_f) / (exact.m_dot_f if meaningful else fuel_scale))
    return worst


def build_table(design, tau, detail=True, grids=GRIDS):
    """Tabulate an engine, refining the grid until it agrees with run_cycle within ACCURACY_TARGET.

    Inputs:
        design: EngineInputs; its altitude, speed, hot-day offset and density option are not used.
        tau: spool time constant [s].
        detail: also tabulate the display values (the T-s diagram).
    Output:
        FlightTable; `error` is its measured error. An engine without any static thrust can
        never start its takeoff roll, so its table is not refined.
    """
    static_thrust = run_at(design, 1.0, 0.0, 0.0).performance.thrust
    static_thrust = static_thrust if math.isfinite(static_thrust) else 0.0
    grids = grids if static_thrust > 0.0 else grids[:1]
    details = _build_detail(design, DETAIL_GRID) if detail else {}
    table = None
    for shape in grids:
        f, jet, ram = [], [], []
        for index, node in enumerate(_nodes(shape)):
            result = run_cycle(flight_inputs(design, *node))
            f.append(result.f if math.isfinite(result.f) else 0.0)
            jet.append(jet_term(result))
            if index < shape[1] * shape[2]:  # the ram ratio does not depend on power
                ram.append(_ram_ratio(result))
        table = FlightTable(design, tau, shape, f, jet, ram, DETAIL_GRID, details, static_thrust, 0.0)
        error = measured_error(table)
        table = replace(table, error=error)
        if error <= ACCURACY_TARGET:
            break
    return table


def _rounded(values, digits=6):
    """Round to significant digits, to keep the payload small (far below the interpolation error)."""
    return [float(f"{value:.{digits}g}") for value in values]


def payload(table):
    """Return the table as the JSON-ready dict the browser twin reads (ui/frontend/flight_physics.js)."""
    design = table.design
    return {
        "shape": list(table.shape), "f": _rounded(table.f), "jet": _rounded(table.jet), "ram": _rounded(table.ram),
        "detail_shape": list(table.detail_shape), "detail": {name: _rounded(row) for name, row in table.detail.items()},
        "altitude_top": ISA_TROPOPAUSE_ALTITUDE, "speed_max": SPEED_MAX, "mach_max": MACH_MAX,
        "m_dot_design": design.m_dot_a, "T4_idle": T4_IDLE, "T4_max": design.T4, "tau": table.tau,
        "fuel_mass": design.include_fuel_mass, "T_limit": design.T_blade_limit, "T_caution": T_BLADE_CAUTION_MARGIN,
        "T3_limit": T3_LIMIT, "spool_min": SPOOL_MIN_FRACTION, "spool_max": SPOOL_MAX_FRACTION, "static_thrust": table.static_thrust,
    }
