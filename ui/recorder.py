"""Test-cell data recorder for the live strip charts (SPEC 14.6 item 2). Pure, no Streamlit.

The browser plays each spool-up transient from the moment its page loads, so it
only knows what happens after that. To give the strip charts a continuous history
across throttle and setting changes, each bench keeps a short log of segments in
session state. A segment is one stretch of constant design inputs and one
transient. It closes when the throttle command (a new transient) or any input (a new
design) changes, and a new one starts at the same engine time.

On each render the part of the log inside the recorder window is re-evaluated with
the cycle model: T4 from the exact solution of the lag equation (spool.T4_at), then
run_cycle at the quasi-steady inputs, as for every other playback sample.

Engine time is the recorder's clock: seconds since START, frozen while the playback
is paused.
"""

from dataclasses import dataclass, replace

import numpy as np

from thermo import EngineInputs, run_cycle
from thermo.dynamics import commanded_T4, quasi_steady_inputs, throttle_at
from ui import spool

WINDOW = 30.0  # s, recorder window shown in the strip charts
RATE = 4.0  # 1/s, history samples per second of engine time
MAX_SEGMENTS = 64  # -, cap on the log length
N_PER_KN = 1000.0  # N/kN
FIELDS = ("thrust", "T4", "T4_cmd", "m_dot_f", "m_dot_a")


@dataclass(frozen=True)
class Segment:
    """One stretch of the recorder log.

    Fields:
        design_values: sorted (field, value) pairs of the EngineInputs in force.
        transient: ui.spool.Transient being played.
        engine_start: engine time at t_from [s].
        t_from: playback time of the transient where the segment starts [s].
        t_to: playback time where it ended [s], or None while it is the open segment.
    """

    design_values: tuple
    transient: spool.Transient
    engine_start: float
    t_from: float
    t_to: float | None = None

    def end_time(self, now):
        """Return the playback time at which this segment ends (now, while open) [s]."""
        return self.t_to if self.t_to is not None else spool.played(self.transient, now)

    def engine_time(self, t):
        """Return the engine time at playback time t of this segment [s]."""
        return self.engine_start + (t - self.t_from)


@dataclass(frozen=True)
class Change:
    """What changed at the latest update (used to animate from the old state).

    Fields:
        design_values: the design before the change.
        transient: the transient before the change.
        t: playback time of that transient at the change [s].
    """

    design_values: tuple
    transient: spool.Transient
    t: float


def engine_time(log, now):
    """Return the engine time reached at wall-clock time `now` [s] (0 for an empty log)."""
    if not log:
        return 0.0
    last = log[-1]
    return last.engine_time(last.end_time(now))


def update(log, design_values, transient, now):
    """Return the log for the current design and transient, and what changed.

    Inputs:
        log: tuple of Segment (oldest first), possibly empty.
        design_values: sorted (field, value) pairs of the current EngineInputs.
        transient: current spool.Transient, or None when the engine is stopped.
        now: wall-clock time [s].
    Output:
        (new log, Change or None). The log is empty when the engine is stopped. A
        Change is returned only when the design inputs changed with the engine
        running, which is when the display animates from the old state.
    """
    if transient is None:
        return (), None
    if not log:
        return (Segment(design_values, transient, 0.0, spool.played(transient, now)),), None
    last = log[-1]
    if last.transient == transient and last.design_values == design_values:
        return log, None
    t_close = spool.played(last.transient, now)
    closed = replace(last, t_to=t_close)
    start = closed.engine_time(t_close)
    t_from = spool.played(transient, now)
    opened = Segment(design_values, transient, start, t_from)
    kept = tuple(segment for segment in log[:-1] if segment.engine_time(segment.end_time(now)) >= start - WINDOW)
    new_log = (kept + (closed, opened))[-MAX_SEGMENTS:]
    change = Change(last.design_values, last.transient, t_close) if last.design_values != design_values else None
    return new_log, change


def point(design, transient, t):
    """Return the recorded quantities at playback time t of a transient.

    Inputs:
        design: EngineInputs (design.T4 = maximum T4).
        transient: spool.Transient.
        t: playback time [s].
    Output:
        dict: thrust [kN], T4 and T4_cmd [K], m_dot_f and m_dot_a [kg/s].
    Equations:
        T4 from the exact lag solution (spool.T4_at); run_cycle at
        quasi_steady_inputs(design, T4) (SPEC 5).
    """
    T4 = spool.T4_at(transient, t)  # exact solution of dT4/dt = (T4_cmd - T4)/tau
    result = run_cycle(quasi_steady_inputs(design, T4))
    T4_cmd = commanded_T4(throttle_at(t, transient.schedule), transient.T4_max)
    return {
        "thrust": result.performance.thrust / N_PER_KN,
        "T4": T4,
        "T4_cmd": T4_cmd,
        "m_dot_f": result.m_dot_f,
        "m_dot_a": result.m_dot_a,
    }


def history(log, now, window=WINDOW, rate=RATE):
    """Return the recorded history inside the window ending now.

    Inputs:
        log: tuple of Segment.
        now: wall-clock time [s].
        window: window length [s].
        rate: samples per second [1/s].
    Output:
        dict of lists: t (engine time [s]) and each of FIELDS. A segment's last point
        and the next segment's first point share an engine time, so a step change
        shows as a vertical line.
    """
    columns = {name: [] for name in ("t",) + FIELDS}
    if not log:
        return columns
    window_start = engine_time(log, now) - window
    for segment in log:
        t_end = segment.end_time(now)
        t_start = max(segment.t_from, segment.t_from + window_start - segment.engine_start)
        if t_end <= t_start:
            continue
        times = np.append(np.arange(t_start, t_end, 1.0 / rate), t_end)
        design = EngineInputs(**dict(segment.design_values))
        for t in times:
            values = point(design, segment.transient, float(t))
            columns["t"].append(segment.engine_time(float(t)))
            for name in FIELDS:
                columns[name].append(values[name])
    return columns
