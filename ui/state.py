"""Session state for the equipment controls (SPEC 8.3).

Every control is a widget whose value lives in st.session_state under a CONTROL_KEYS
key. initialize() runs on every page (from app.py), seeds the SPEC 4.2 defaults on
the first visit, and re-assigns the existing values so Streamlit keeps them when the
user moves to a page that does not show the controls. Nothing is written to disk:
saved cases also live in session state (SPEC 13).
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

CONTROL_PREFIX = "ctl_"
DEFAULT_THROTTLE = 100  # %, full throttle reproduces the SPEC 4.2 default operating point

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
CONTROL_KEYS = {name: CONTROL_PREFIX + name for name in CONTROL_DEFAULTS}

RUNNING_KEY = "engine_running"
SAVED_CASES_KEY = "saved_cases"
TRANSIENT_KEY = "spool_transient"  # ui.spool.Transient being played, or None
SHOW_HISTORY_KEY = "show_time_history"
PERCENT = 100.0  # throttle percent per unit fraction


def control_key(name):
    """Return the session-state key of a control, e.g. "ctl_r_p"."""
    return CONTROL_KEYS[name]


def initialize():
    """Seed defaults on the first run and keep control values across page changes."""
    for name, default in CONTROL_DEFAULTS.items():
        key = CONTROL_KEYS[name]
        # Re-assigning an existing value stops Streamlit from discarding it on pages
        # that do not draw the widget.
        st.session_state[key] = st.session_state[key] if key in st.session_state else default
    st.session_state.setdefault(RUNNING_KEY, False)
    st.session_state.setdefault(SAVED_CASES_KEY, [])
    st.session_state.setdefault(TRANSIENT_KEY, None)
    st.session_state.setdefault(SHOW_HISTORY_KEY, False)


def design_inputs():
    """Return the EngineInputs set by the controls (T4 = the maximum T4)."""
    return EngineInputs(**{name: st.session_state[CONTROL_KEYS[name]] for name in INPUT_DEFAULTS})


def throttle_percent():
    """Return the throttle setting [%]."""
    return st.session_state[CONTROL_KEYS["throttle"]]


def is_running():
    """Return whether the engine has been started."""
    return st.session_state[RUNNING_KEY]


def spool_tau():
    """Return the spool-up time constant [s]."""
    return st.session_state[CONTROL_KEYS["tau"]]


def start_engine():
    """Button callback: start the engine; it spools up from idle to the throttle setting."""
    st.session_state[RUNNING_KEY] = True
    st.session_state[TRANSIENT_KEY] = None


def shut_down_engine():
    """Button callback: shut the engine down."""
    st.session_state[RUNNING_KEY] = False
    st.session_state[TRANSIENT_KEY] = None


def reset_test_cell():
    """Button callback: engine off and every control back to its default."""
    st.session_state[RUNNING_KEY] = False
    st.session_state[TRANSIENT_KEY] = None
    st.session_state[SHOW_HISTORY_KEY] = False
    for name, default in CONTROL_DEFAULTS.items():
        st.session_state[CONTROL_KEYS[name]] = default


def current_transient(design, throttle, tau, now):
    """Return the spool-up playback for the current command, starting a new one if it changed.

    Inputs:
        design: EngineInputs at the design settings (design.T4 = maximum T4).
        throttle: throttle setting [%].
        tau: spool time constant [s].
        now: wall-clock time [s].
    Output:
        ui.spool.Transient, or None when the engine is stopped.
    """
    if not is_running():
        st.session_state[TRANSIENT_KEY] = None
        return None
    transient = spool.follow_command(st.session_state[TRANSIENT_KEY], throttle / PERCENT, design.T4, tau, now)
    st.session_state[TRANSIENT_KEY] = transient
    return transient


def spool_in_progress(now=None):
    """Return True while a spool-up playback is still running or paused before its end."""
    transient = st.session_state.get(TRANSIENT_KEY)
    now = time.time() if now is None else now
    return transient is not None and not spool.is_settled(transient, now)


def spool_paused():
    """Return True if the spool-up playback is paused."""
    transient = st.session_state.get(TRANSIENT_KEY)
    return transient is not None and transient.paused_at is not None


def toggle_pause():
    """Button callback: pause the spool-up playback, or resume it."""
    transient = st.session_state[TRANSIENT_KEY]
    if transient is None:
        return
    now = time.time()
    paused = transient.paused_at is not None
    if not paused and spool.is_settled(transient, now):
        return  # the playback already finished in the browser; nothing to pause
    st.session_state[TRANSIENT_KEY] = spool.resume(transient, now) if paused else spool.pause(transient, now)


def run_time_history():
    """Button callback: play the scripted idle -> max -> cruise run (SPEC 8.4) and show its plot.

    The throttle control moves to the schedule's final (cruise) setting, so the
    playback ends on the operating point the controls show.
    """
    design = design_inputs()
    st.session_state[CONTROL_KEYS["throttle"]] = round(PERCENT * SCRIPTED_THROTTLE_SCHEDULE[-1][1])
    st.session_state[RUNNING_KEY] = True
    st.session_state[SHOW_HISTORY_KEY] = True
    st.session_state[TRANSIENT_KEY] = spool.new_transient(
        SCRIPTED_THROTTLE_SCHEDULE, spool.idle_T4(design.T4), design.T4, spool_tau(), time.time()
    )


def show_time_history():
    """Return True once the scripted time history has been run this session."""
    return st.session_state[SHOW_HISTORY_KEY]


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
