"""Spool-up playback bookkeeping (SPEC 5 and 8.3). Pure functions, no Streamlit.

How the quasi-steady spool-up is shown without driving animation by reruns:
 1. When the throttle command changes, Python integrates the lag equation once with
    solve_ivp (thermo.dynamics.simulate_rk45) and evaluates the cycle at each sample.
 2. The browser component plays those samples back in real time.
 3. Python keeps the wall-clock time at which playback started, so on any later
    rerun it knows how far the playback has got. A new command arriving
    mid-transient starts from the T4 the engine has actually reached, computed with
    the exact solution of the lag equation (thermo.dynamics.step_T4).
Pause and resume freeze and restart that clock.
"""

from dataclasses import dataclass, replace

from thermo.constants import T4_IDLE
from thermo.dynamics import clip_tau, commanded_T4, step_T4

SETTLING_TIME_CONSTANTS = 7.0  # -, playback runs 7*tau past the last command change (0.09 % left)
SAMPLES_PER_SECOND = 15.0  # 1/s, playback sample rate; the browser interpolates between samples
MAX_SAMPLES = 500  # -, cap on samples sent to the browser
MIN_SAMPLES = 2  # -
COMMAND_TOLERANCE = 1e-9  # -, throttle fractions closer than this are the same command
SETTLED_T4_TOLERANCE = 1e-9  # K, a transient starting this close to its target has nothing to play


@dataclass(frozen=True)
class Transient:
    """One spool-up playback.

    Fields:
        schedule: ((start time [s], throttle fraction [-]), ...), first at t = 0.
        T4_initial: T4 at t = 0 [K].
        T4_max: maximum T4 the throttle maps to [K] (design.T4 when computed).
        tau: lag time constant [s].
        start_wall: wall-clock time at which playback time was 0 [s].
        paused_at: playback time at which it was paused [s], or None if running.
    """

    schedule: tuple
    T4_initial: float
    T4_max: float
    tau: float
    start_wall: float
    paused_at: float | None = None

    @property
    def t_end(self):
        """Return the playback duration [s]: last command change plus SETTLING_TIME_CONSTANTS*tau."""
        return self.schedule[-1][0] + SETTLING_TIME_CONSTANTS * self.tau

    @property
    def final_throttle(self):
        """Return the throttle fraction the transient ends at [-]."""
        return self.schedule[-1][1]


def new_transient(schedule, T4_initial, T4_max, tau, now):
    """Start a playback at wall-clock time `now`.

    Inputs:
        schedule: ((t [s], throttle fraction [-]), ...), first at t = 0.
        T4_initial: starting T4 [K].
        T4_max: maximum T4 [K].
        tau: time constant [s], clipped to its adjustable range.
        now: wall-clock time [s].
    Output:
        Transient.
    """
    return Transient(tuple(schedule), float(T4_initial), float(T4_max), clip_tau(tau), float(now))


def idle_T4(T4_max, T4_idle=T4_IDLE):
    """Return the steady T4 at zero throttle [K]."""
    return commanded_T4(0.0, T4_max, T4_idle)


def elapsed(transient, now):
    """Return the playback time reached at wall-clock time `now` [s], within [0, t_end]."""
    played = transient.paused_at if transient.paused_at is not None else now - transient.start_wall
    return min(max(played, 0.0), transient.t_end)


def played(transient, now):
    """Return the playback time reached at wall-clock time `now` [s], not clipped at t_end.

    Past t_end the engine sits at its steady point, but this clock keeps running (the
    data recorder scrolls on); it stops while the playback is paused.
    """
    played_time = transient.paused_at if transient.paused_at is not None else now - transient.start_wall
    return max(played_time, 0.0)


def is_settled(transient, now, T4_idle=T4_IDLE):
    """Return True once the playback has reached its end, or if there is nothing to play.

    A single-command transient that already starts at its commanded T4 (for example
    START ENGINE with the throttle at idle) is settled from the start.
    """
    if len(transient.schedule) == 1:
        target = commanded_T4(transient.final_throttle, transient.T4_max, T4_idle)
        if abs(transient.T4_initial - target) <= SETTLED_T4_TOLERANCE:
            return True
    return elapsed(transient, now) >= transient.t_end


def T4_at(transient, t, T4_idle=T4_IDLE):
    """Return T4 at playback time t from the exact solution of the lag equation.

    Inputs:
        transient: Transient.
        t: playback time [s].
        T4_idle: idle T4 [K].
    Output:
        T4 [K].
    Equation:
        On each segment of constant command: T4 = T4_cmd + (T4_start - T4_cmd)*exp(-dt/tau).
    """
    T4 = transient.T4_initial
    schedule = transient.schedule
    for index, (start, throttle) in enumerate(schedule):
        if t <= start:
            break
        end = schedule[index + 1][0] if index + 1 < len(schedule) else float("inf")
        T4_cmd = commanded_T4(throttle, transient.T4_max, T4_idle)
        T4 = step_T4(T4, T4_cmd, min(t, end) - start, transient.tau)  # exact lag solution over the segment
    return T4


def matches_command(transient, throttle_fraction, T4_max, tau):
    """Return True if the transient ends at this throttle, maximum T4 and time constant."""
    return (
        abs(transient.final_throttle - throttle_fraction) < COMMAND_TOLERANCE
        and transient.T4_max == T4_max
        and transient.tau == clip_tau(tau)
    )


def follow_command(transient, throttle_fraction, T4_max, tau, now, T4_idle=T4_IDLE):
    """Return the transient to play for the current command.

    Inputs:
        transient: current Transient, or None when the engine has just started.
        throttle_fraction: commanded throttle [-].
        T4_max: maximum T4 [K].
        tau: time constant [s].
        now: wall-clock time [s].
        T4_idle: idle T4 [K].
    Output:
        The same Transient if the command is unchanged; otherwise a new one that
        starts now from the T4 reached so far (from idle on a fresh start).
    """
    if transient is not None and matches_command(transient, throttle_fraction, T4_max, tau):
        return transient
    if transient is None:
        T4_start = idle_T4(T4_max, T4_idle)  # START ENGINE: spool up from idle
    else:
        T4_start = T4_at(transient, elapsed(transient, now), T4_idle)
    return new_transient(((0.0, throttle_fraction),), T4_start, T4_max, tau, now)


def pause(transient, now):
    """Freeze playback at its current time."""
    if transient.paused_at is not None:
        return transient
    return replace(transient, paused_at=elapsed(transient, now))


def resume(transient, now):
    """Restart playback from where it was paused."""
    if transient.paused_at is None:
        return transient
    return replace(transient, start_wall=now - transient.paused_at, paused_at=None)


def sample_count(transient):
    """Return the number of playback samples to compute for a transient."""
    count = round(transient.t_end * SAMPLES_PER_SECOND) + 1
    return int(min(max(count, MIN_SAMPLES), MAX_SAMPLES))
