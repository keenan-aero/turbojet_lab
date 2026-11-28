"""Quasi-steady spool-up time simulation (SPEC 5).

QUASI-STEADY ASSUMPTION: the cycle itself is steady (SSSF). Only T4 and the air
mass flow change with time, and at each instant the engine is treated as being in
steady state at those values through run_cycle(). This models throttle response;
it does not model rotor inertia or unsteady gas dynamics.
"""

import math
from dataclasses import dataclass, replace

import numpy as np
from scipy.integrate import solve_ivp

from thermo.constants import (
    CONVERGENCE_THRUST_FLOOR,
    FIXED_STEP_DEFAULT,
    HISTORY_OUTPUT_POINTS,
    RK45_ATOL_DEFAULT,
    RK45_RTOL_DEFAULT,
    SCHEDULE_TIME_TOLERANCE,
    SPOOL_FRACTION_SPAN,
    SPOOL_MAX_FRACTION,
    SPOOL_MIN_FRACTION,
    SPOOL_TAU_DEFAULT,
    SPOOL_TAU_MAX,
    SPOOL_TAU_MIN,
    T4_IDLE,
    THROTTLE_MAX,
    THROTTLE_MIN,
)
from thermo.engine import run_cycle


@dataclass(frozen=True, eq=False)
class TimeHistory:
    """Time history of a spool-up run; all fields are equal-length arrays.

    Fields:
        t [s], throttle [-], T4_cmd [K], T4 [K], m_dot_a [kg/s], m_dot_f [kg/s],
        thrust [N], valid [bool].
    """

    t: np.ndarray
    throttle: np.ndarray
    T4_cmd: np.ndarray
    T4: np.ndarray
    m_dot_a: np.ndarray
    m_dot_f: np.ndarray
    thrust: np.ndarray
    valid: np.ndarray


def clip_tau(tau):
    """Limit the spool time constant to its adjustable range.

    Inputs:
        tau: requested time constant [s].
    Output:
        Time constant within [0.5, 5] s.
    Equation: none.
    """
    return min(max(tau, SPOOL_TAU_MIN), SPOOL_TAU_MAX)


def commanded_T4(throttle, T4_max, T4_idle=T4_IDLE):
    """Map a throttle setting to the commanded turbine inlet temperature.

    If T4_max is at or below idle there is no throttle range, so the command is T4_max.

    Inputs:
        throttle: throttle fraction [-], limited to 0 to 1.
        T4_max: the user's maximum T4 setting [K].
        T4_idle: idle T4 [K].
    Output:
        Commanded T4 [K].
    Equation:
        T4_cmd = T4_idle + throttle*(T4_max - T4_idle).
    """
    if T4_max <= T4_idle:
        return T4_max
    throttle = min(max(throttle, THROTTLE_MIN), THROTTLE_MAX)
    return T4_idle + throttle * (T4_max - T4_idle)  # T4_cmd = T4_idle + throttle*(T4_max - T4_idle)


def spool_fraction(T4, T4_max, T4_idle=T4_IDLE):
    """Return the air-flow fraction for the current spool state.

    If T4_max is at or below idle there is no spool range, so the fraction is 1.

    Inputs:
        T4: current turbine inlet temperature [K].
        T4_max: the user's maximum T4 setting [K].
        T4_idle: idle T4 [K].
    Output:
        m_dot_a/m_dot_design [-], within [0.4, 1.0].
    Equation:
        fraction = 0.4 + 0.6*(T4 - T4_idle)/(T4_max - T4_idle), clipped to [0.4, 1.0].
    """
    if T4_max <= T4_idle:
        return SPOOL_MAX_FRACTION
    fraction = SPOOL_MIN_FRACTION + SPOOL_FRACTION_SPAN * (T4 - T4_idle) / (T4_max - T4_idle)  # 0.4 + 0.6*spool
    return min(max(fraction, SPOOL_MIN_FRACTION), SPOOL_MAX_FRACTION)


def dT4_dt(T4, T4_cmd, tau):
    """Return the rate of change of T4.

    Inputs:
        T4: current turbine inlet temperature [K].
        T4_cmd: commanded T4 [K].
        tau: time constant [s].
    Output:
        dT4/dt [K/s].
    Equation:
        dT4/dt = (T4_cmd - T4)/tau.
    """
    return (T4_cmd - T4) / tau  # dT4/dt = (T4_cmd - T4)/tau


def step_T4(T4, T4_cmd, dt, tau):
    """Advance T4 by one fixed time step, for real-time UI use.

    Uses the exact solution of the lag equation for a command held constant over
    the step, so it stays stable for any frame time.

    Inputs:
        T4: current turbine inlet temperature [K].
        T4_cmd: commanded T4, held constant over the step [K].
        dt: time step [s].
        tau: time constant [s].
    Output:
        T4 at the end of the step [K].
    Equation:
        T4(t + dt) = T4_cmd + (T4(t) - T4_cmd)*exp(-dt/tau).
    """
    return T4_cmd + (T4 - T4_cmd) * math.exp(-dt / tau)  # exact solution of dT4/dt = (T4_cmd - T4)/tau


def quasi_steady_inputs(design, T4, T4_idle=T4_IDLE):
    """Return the steady-cycle inputs for the current spool state.

    Inputs:
        design: EngineInputs whose T4 is the user's maximum and whose m_dot_a is the
            design air flow [kg/s].
        T4: current turbine inlet temperature [K].
        T4_idle: idle T4 [K].
    Output:
        EngineInputs at the current T4 and air flow.
    Equation:
        m_dot_a(t) = m_dot_design*spool_fraction(T4).
    """
    m_dot_a = design.m_dot_a * spool_fraction(T4, design.T4, T4_idle)  # m_dot_a = m_dot_design*fraction
    return replace(design, T4=T4, m_dot_a=m_dot_a)


def throttle_at(t, schedule):
    """Return the throttle setting at a given time.

    Inputs:
        t: time [s].
        schedule: sequence of (start time [s], throttle [-]) sorted by time.
    Output:
        Throttle [-], held constant between schedule entries.
    Equation: none.
    """
    throttle = schedule[0][1]
    for start_time, setting in schedule:
        if start_time <= t + SCHEDULE_TIME_TOLERANCE:
            throttle = setting
    return throttle


def _build_history(design, t, T4, schedule, T4_idle):
    """Evaluate the quasi-steady cycle along a T4 time history.

    Inputs:
        design: EngineInputs at maximum throttle.
        t [s] and T4 [K]: arrays of equal length.
        schedule: throttle schedule.
        T4_idle: idle T4 [K].
    Output:
        TimeHistory.
    Equation:
        Calls run_cycle at each sample (quasi-steady assumption).
    """
    results = [run_cycle(quasi_steady_inputs(design, value, T4_idle)) for value in T4]
    throttle = np.array([throttle_at(time, schedule) for time in t])
    return TimeHistory(
        t=t,
        throttle=throttle,
        T4_cmd=np.array([commanded_T4(setting, design.T4, T4_idle) for setting in throttle]),
        T4=T4,
        m_dot_a=np.array([result.m_dot_a for result in results]),
        m_dot_f=np.array([result.m_dot_f for result in results]),
        thrust=np.array([result.performance.thrust for result in results]),
        valid=np.array([result.valid for result in results]),
    )


def simulate_rk45(
    design,
    schedule,
    t_end,
    tau=SPOOL_TAU_DEFAULT,
    T4_idle=T4_IDLE,
    rtol=RK45_RTOL_DEFAULT,
    atol=RK45_ATOL_DEFAULT,
    n_output=HISTORY_OUTPUT_POINTS,
    T4_initial=None,
):
    """Integrate a scripted throttle run with solve_ivp (RK45).

    The integration restarts at each throttle change so the solver never steps
    across a discontinuity in the command. T4 starts in equilibrium with the first
    throttle setting, or at T4_initial if given (a new command arriving mid-transient).

    Inputs:
        design: EngineInputs at maximum throttle.
        schedule: sequence of (start time [s], throttle [-]) sorted by time, first at 0.
        t_end: run duration [s].
        tau: time constant [s], limited to its adjustable range.
        T4_idle: idle T4 [K].
        rtol [-], atol [K]: solver tolerances.
        n_output: number of output samples [-].
        T4_initial: T4 at t = 0 [K], or None for equilibrium with the first setting.
    Output:
        TimeHistory.
    Equation:
        dT4/dt = (T4_cmd - T4)/tau.
    """
    tau = clip_tau(tau)
    t_output = np.linspace(0.0, t_end, n_output)
    T4_output = np.empty_like(t_output)
    breakpoints = [time for time, _ in schedule if 0.0 < time < t_end]
    edges = [0.0] + breakpoints + [t_end]
    T4_now = commanded_T4(schedule[0][1], design.T4, T4_idle) if T4_initial is None else T4_initial

    for segment, (start, end) in enumerate(zip(edges[:-1], edges[1:])):
        T4_cmd = commanded_T4(throttle_at(start, schedule), design.T4, T4_idle)
        is_last = segment == len(edges) - 2
        in_segment = (t_output >= start) & ((t_output <= end) if is_last else (t_output < end))
        t_eval = np.unique(np.append(t_output[in_segment], end))
        solution = solve_ivp(
            lambda _t, y: [dT4_dt(y[0], T4_cmd, tau)],
            (start, end),
            [T4_now],
            method="RK45",
            t_eval=t_eval,
            rtol=rtol,
            atol=atol,
        )
        T4_output[in_segment] = np.interp(t_output[in_segment], solution.t, solution.y[0])
        T4_now = solution.y[0][-1]

    return _build_history(design, t_output, T4_output, schedule, T4_idle)


def simulate_fixed_step(
    design, schedule, t_end, dt=FIXED_STEP_DEFAULT, tau=SPOOL_TAU_DEFAULT, T4_idle=T4_IDLE
):
    """Run a throttle schedule with the fixed-step update used by the real-time UI.

    Inputs:
        design: EngineInputs at maximum throttle.
        schedule: sequence of (start time [s], throttle [-]) sorted by time, first at 0.
        t_end: run duration [s].
        dt: time step [s].
        tau: time constant [s], limited to its adjustable range.
        T4_idle: idle T4 [K].
    Output:
        TimeHistory.
    Equation:
        T4(t + dt) = T4_cmd + (T4(t) - T4_cmd)*exp(-dt/tau).
    """
    tau = clip_tau(tau)
    n_steps = round(t_end / dt)
    t = dt * np.arange(n_steps + 1)
    T4 = np.empty_like(t)
    T4[0] = commanded_T4(schedule[0][1], design.T4, T4_idle)
    for index in range(n_steps):
        T4_cmd = commanded_T4(throttle_at(t[index], schedule), design.T4, T4_idle)
        T4[index + 1] = step_T4(T4[index], T4_cmd, dt, tau)
    return _build_history(design, t, T4, schedule, T4_idle)


def _max_relative_difference(first, second):
    """Return the largest relative difference across the histories' signals.

    Inputs:
        first, second: TimeHistory objects sampled at the same times.
    Output:
        Maximum relative difference [-] over T4, air flow, fuel flow and thrust.
    Equation:
        max(|a - b|/max(|b|, floor)).
    """
    largest = 0.0
    for name in ("T4", "m_dot_a", "m_dot_f", "thrust"):
        a = getattr(first, name)
        b = getattr(second, name)
        difference = np.abs(a - b) / np.maximum(np.abs(b), CONVERGENCE_THRUST_FLOOR)  # |a - b|/max(|b|, floor)
        largest = max(largest, float(np.max(difference)))
    return largest


def solver_convergence(
    design,
    schedule,
    t_end,
    dt=FIXED_STEP_DEFAULT,
    tau=SPOOL_TAU_DEFAULT,
    T4_idle=T4_IDLE,
    rtol=RK45_RTOL_DEFAULT,
    atol=RK45_ATOL_DEFAULT,
):
    """Measure how much the time histories change when the numerics are refined.

    Inputs:
        design: EngineInputs at maximum throttle.
        schedule: throttle schedule with change times on the dt grid.
        t_end: run duration [s].
        dt: fixed time step [s]; compared against dt/2.
        tau: time constant [s].
        T4_idle: idle T4 [K].
        rtol [-], atol [K]: RK45 tolerances; compared against half of each.
    Output:
        Dict of maximum relative differences [-]: "rk45_tolerance_halved",
        "fixed_step_halved" and "rk45_vs_fixed_step".
    Equation:
        max(|a - b|/max(|b|, floor)) over T4, air flow, fuel flow and thrust.
    """
    n_output = round(t_end / dt) + 1
    rk45 = simulate_rk45(design, schedule, t_end, tau, T4_idle, rtol, atol, n_output)
    rk45_fine = simulate_rk45(design, schedule, t_end, tau, T4_idle, rtol / 2.0, atol / 2.0, n_output)

    fixed = simulate_fixed_step(design, schedule, t_end, dt, tau, T4_idle)
    fixed_fine = simulate_fixed_step(design, schedule, t_end, dt / 2.0, tau, T4_idle)
    # Every second fine sample lines up with a coarse sample.
    fixed_fine_on_coarse_grid = TimeHistory(
        **{name: getattr(fixed_fine, name)[::2] for name in TimeHistory.__dataclass_fields__}
    )

    return {
        "rk45_tolerance_halved": _max_relative_difference(rk45, rk45_fine),
        "fixed_step_halved": _max_relative_difference(fixed, fixed_fine_on_coarse_grid),
        "rk45_vs_fixed_step": _max_relative_difference(rk45, fixed),
    }
