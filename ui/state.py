"""Session state for the equipment controls (SPEC 8.3).

A Bench is one complete set of engine controls plus the engine's running state and
spool-up playback. Free Play and Missions each have their own bench, so playing a
mission never disturbs the Free Play setup.

Every control is a widget whose value lives in st.session_state under the bench's
key for it. initialize() runs on every page (from app.py), seeds the SPEC 4.2
defaults on the first visit, and re-assigns the existing values so Streamlit keeps
them when the user moves to a page that does not show the controls. Nothing is
written to disk: saved cases also live in session state (SPEC 13).
"""

import time

import streamlit as st

from thermo import EngineInputs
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
    SCRIPTED_THROTTLE_SCHEDULE,
    SPOOL_TAU_DEFAULT,
    T_BLADE_LIMIT_DEFAULT,
)
from ui import spool
from ui.operating import inputs_to_dict

DEFAULT_THROTTLE = 100  # %, full throttle reproduces the SPEC 4.2 default operating point
PERCENT = 100.0  # throttle percent per unit fraction

# EngineInputs field (T4 is the maximum T4 the throttle can command) -> default value.
INPUT_DEFAULTS = {
    "altitude": DEFAULT_ALTITUDE,
    "delta_T_amb": DEFAULT_DELTA_T_AMB,
    "V0": DEFAULT_V0,
    "m_dot_a": DEFAULT_M_DOT_A,
    "r_p": DEFAULT_R_P,
    "T4": DEFAULT_T4,
    "eta_d": DEFAULT_ETA_D,
    "eta_c": DEFAULT_ETA_C,
    "eta_b": DEFAULT_ETA_B,
    "dp_b_frac": DEFAULT_DP_B_FRAC,
    "eta_t": DEFAULT_ETA_T,
    "eta_m": DEFAULT_ETA_M,
    "eta_n": DEFAULT_ETA_N,
    "LHV": LHV_JET_A,
    "gas_model": GAS_MODEL_COLD_AIR,
    "include_fuel_mass": True,
    "T_blade_limit": T_BLADE_LIMIT_DEFAULT,
    "scale_mass_flow_with_density": False,
}
CONTROL_DEFAULTS = {**INPUT_DEFAULTS, "throttle": DEFAULT_THROTTLE, "tau": SPOOL_TAU_DEFAULT}
SAVED_CASES_KEY = "saved_cases"


class Bench:
    """One set of engine controls and engine state, stored in session state under a key prefix."""

    def __init__(self, prefix):
        """Create a bench whose session-state keys all start with `prefix`."""
        self.prefix = prefix
        self.keys = {name: prefix + name for name in CONTROL_DEFAULTS}
        self.running_key = prefix + "engine_running"
        self.transient_key = prefix + "spool_transient"  # ui.spool.Transient being played, or None
        self.history_key = prefix + "show_time_history"
        self.recorder_key = prefix + "recorder_log"  # ui.recorder segments for the live strip charts

    # --- Controls -------------------------------------------------------------------------

    def control_key(self, name):
        """Return the session-state key of a control, e.g. "ctl_r_p"."""
        return self.keys[name]

    def initialize(self):
        """Seed defaults on the first run and keep control values across page changes."""
        for name, default in CONTROL_DEFAULTS.items():
            key = self.keys[name]
            # Re-assigning an existing value stops Streamlit from discarding it on pages
            # that do not draw the widget.
            st.session_state[key] = st.session_state[key] if key in st.session_state else default
        st.session_state.setdefault(self.running_key, False)
        st.session_state.setdefault(self.transient_key, None)
        st.session_state.setdefault(self.history_key, False)
        st.session_state.setdefault(self.recorder_key, ())

    def set_controls(self, values):
        """Set control values (only from a callback or before the widgets are drawn)."""
        for name, value in values.items():
            st.session_state[self.keys[name]] = value

    def design_inputs(self):
        """Return the EngineInputs set by the controls (T4 = the maximum T4)."""
        return EngineInputs(**{name: st.session_state[self.keys[name]] for name in INPUT_DEFAULTS})

    def throttle_percent(self):
        """Return the throttle setting [%]."""
        return st.session_state[self.keys["throttle"]]

    def spool_tau(self):
        """Return the spool-up time constant [s]."""
        return st.session_state[self.keys["tau"]]

    # --- Engine state (button callbacks) -------------------------------------------------------

    def is_running(self):
        """Return whether the engine has been started."""
        return st.session_state[self.running_key]

    def start_engine(self):
        """Button callback: start the engine; it spools up from idle to the throttle setting."""
        st.session_state[self.running_key] = True
        st.session_state[self.transient_key] = None
        st.session_state[self.recorder_key] = ()

    def shut_down_engine(self):
        """Button callback: shut the engine down."""
        st.session_state[self.running_key] = False
        st.session_state[self.transient_key] = None
        st.session_state[self.recorder_key] = ()

    def reset(self, overrides=None):
        """Engine off and every control back to its default, then apply `overrides`.

        Input:
            overrides: dict of control name -> value (a mission's setup), or None.
        """
        st.session_state[self.running_key] = False
        st.session_state[self.transient_key] = None
        st.session_state[self.history_key] = False
        st.session_state[self.recorder_key] = ()
        self.set_controls(CONTROL_DEFAULTS)
        self.set_controls(overrides or {})

    # --- Spool-up playback -----------------------------------------------------------------------

    def transient(self):
        """Return the spool-up playback, or None."""
        return st.session_state.get(self.transient_key)

    def current_transient(self, design, throttle, tau, now):
        """Return the spool-up playback for the current command, starting a new one if it changed.

        Inputs:
            design: EngineInputs at the design settings (design.T4 = maximum T4).
            throttle: throttle setting [%].
            tau: spool time constant [s].
            now: wall-clock time [s].
        Output:
            ui.spool.Transient, or None when the engine is stopped.
        """
        if not self.is_running():
            st.session_state[self.transient_key] = None
            return None
        transient = spool.follow_command(self.transient(), throttle / PERCENT, design.T4, tau, now)
        st.session_state[self.transient_key] = transient
        return transient

    def spool_in_progress(self, now=None):
        """Return True while a spool-up playback has not reached its end."""
        transient = self.transient()
        now = time.time() if now is None else now
        return transient is not None and not spool.is_settled(transient, now)

    def spool_remaining(self, now=None):
        """Return the playback time left before the engine settles [s] (0 when settled)."""
        transient = self.transient()
        now = time.time() if now is None else now
        if transient is None or spool.is_settled(transient, now):
            return 0.0
        return transient.t_end - spool.elapsed(transient, now)

    def spool_paused(self):
        """Return True if the spool-up playback is paused."""
        transient = self.transient()
        return transient is not None and transient.paused_at is not None

    def toggle_pause(self):
        """Button callback: pause the spool-up playback, or resume it."""
        transient = self.transient()
        if transient is None:
            return
        now = time.time()
        paused = transient.paused_at is not None
        if not paused and spool.is_settled(transient, now):
            return  # the playback already finished in the browser; nothing to pause
        st.session_state[self.transient_key] = spool.resume(transient, now) if paused else spool.pause(transient, now)

    def run_time_history(self):
        """Button callback: play the scripted idle -> max -> cruise run (SPEC 8.4) and show its plot.

        The throttle control moves to the schedule's final (cruise) setting, so the
        playback ends on the operating point the controls show.
        """
        design = self.design_inputs()
        st.session_state[self.keys["throttle"]] = round(PERCENT * SCRIPTED_THROTTLE_SCHEDULE[-1][1])
        st.session_state[self.running_key] = True
        st.session_state[self.history_key] = True
        st.session_state[self.recorder_key] = ()
        st.session_state[self.transient_key] = spool.new_transient(
            SCRIPTED_THROTTLE_SCHEDULE, spool.idle_T4(design.T4), design.T4, self.spool_tau(), time.time()
        )

    def recorder_log(self):
        """Return the data-recorder log (tuple of ui.recorder.Segment)."""
        return st.session_state.get(self.recorder_key, ())

    def set_recorder_log(self, log):
        """Store the data-recorder log."""
        st.session_state[self.recorder_key] = log

    def show_time_history(self):
        """Return True once the scripted time history has been run on this bench."""
        return st.session_state[self.history_key]


FREE_PLAY = Bench("ctl_")
MISSION = Bench("msn_")
SIMULATOR = Bench("sim_")  # the Failure Simulator's engine (SPEC 14.7.4), separate from Free Play
BENCHES = (FREE_PLAY, MISSION, SIMULATOR)


def initialize():
    """Prepare every bench and the saved-case list (run on every page from app.py)."""
    for bench in BENCHES:
        bench.initialize()
    st.session_state.setdefault(SAVED_CASES_KEY, [])


def save_case(label, inputs, throttle):
    """Store an operating point for the Comparison Lab (in session state only).

    Inputs:
        label: name shown in the Comparison Lab.
        inputs: EngineInputs at the design (full-throttle) settings.
        throttle: throttle setting [%].
    """
    st.session_state[SAVED_CASES_KEY].append({"label": label, "inputs": inputs_to_dict(inputs), "throttle": throttle})


def saved_cases():
    """Return the list of saved cases."""
    return st.session_state[SAVED_CASES_KEY]
