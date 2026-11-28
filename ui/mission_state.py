"""Mission progress and attempts, kept in session state (SPEC 8.5).

Each player's best score, completion and attempt count per mission live in
st.session_state for the browser session. Missions run on their own bench
(ui.state.MISSION), so they never change the Free Play setup. An attempt is scored
only when the engine is running and its spool-up has settled: the button callback
checks the playback clock and otherwise says how long to wait.
"""

import time

import streamlit as st

from game import diagnosis
from game.missions import MISSIONS, MISSIONS_BY_ID
from game.missions import steady_point
from ui.state import MISSION

ACTIVE_KEY = "mission_active"  # id of the mission being played, or None for the select screen
BEST_KEY = "mission_best"  # id -> best score
PASSED_KEY = "mission_passed"  # id -> True once passed
ATTEMPTS_KEY = "mission_attempts"  # id -> number of scored attempts
DEBRIEF_KEY = "mission_debrief"  # Debrief of the latest attempt at the active mission
NOTICE_KEY = "mission_notice"  # why the latest submit could not be scored
FAULT_KEY = "diagnosis_fault"  # game.diagnosis.Fault of the current test engine
GUESSES_KEY = "diagnosis_guesses"  # components guessed for the current test engine
HINTS_KEY = "diagnosis_hints"  # hint texts after wrong guesses
GUESS_WIDGET_KEY = "diagnosis_guess"  # the component picked in the radio buttons


def initialize():
    """Create the mission keys on the first visit."""
    st.session_state.setdefault(ACTIVE_KEY, None)
    st.session_state.setdefault(BEST_KEY, {mission.id: None for mission in MISSIONS})
    st.session_state.setdefault(PASSED_KEY, {mission.id: False for mission in MISSIONS})
    st.session_state.setdefault(ATTEMPTS_KEY, {mission.id: 0 for mission in MISSIONS})
    st.session_state.setdefault(DEBRIEF_KEY, None)
    st.session_state.setdefault(NOTICE_KEY, None)
    st.session_state.setdefault(FAULT_KEY, None)
    st.session_state.setdefault(GUESSES_KEY, [])
    st.session_state.setdefault(HINTS_KEY, [])


def active():
    """Return the Mission being played, or None on the select screen."""
    return MISSIONS_BY_ID.get(st.session_state[ACTIVE_KEY])


def progress(mission_id):
    """Return (attempts, best score or None, passed) for a mission."""
    return (
        st.session_state[ATTEMPTS_KEY][mission_id],
        st.session_state[BEST_KEY][mission_id],
        st.session_state[PASSED_KEY][mission_id],
    )


def completed_count():
    """Return how many missions have been passed."""
    return sum(st.session_state[PASSED_KEY].values())


def _set_up(mission):
    """Put the mission bench at the mission's starting settings (a new random fault for Diagnosis)."""
    controls = mission.start_controls()
    if mission.kind == "diagnose":
        fault = diagnosis.random_fault()
        st.session_state[FAULT_KEY] = fault
        st.session_state[GUESSES_KEY] = []
        st.session_state[HINTS_KEY] = []
        controls[fault.field] = fault.value
    MISSION.reset(controls)
    st.session_state[DEBRIEF_KEY] = None
    st.session_state[NOTICE_KEY] = None


def start(mission_id):
    """Button callback: open a mission at its starting settings."""
    st.session_state[ACTIVE_KEY] = mission_id
    _set_up(MISSIONS_BY_ID[mission_id])


def restart():
    """Button callback: back to the mission's starting settings (Diagnosis: a new engine)."""
    _set_up(active())


def leave():
    """Button callback: return to the mission-select screen."""
    MISSION.shut_down_engine()
    st.session_state[ACTIVE_KEY] = None
    st.session_state[DEBRIEF_KEY] = None
    st.session_state[NOTICE_KEY] = None


def ready_to_score(now=None):
    """Return (True, None) if the engine is running and settled, else (False, reason)."""
    now = time.time() if now is None else now
    if not MISSION.is_running():
        return False, "Start the engine first: only a running engine that has settled can be scored."
    remaining = MISSION.spool_remaining(now)
    if remaining > 0.0:
        return False, f"The engine is still spooling up. Wait {remaining:.1f} s for it to settle, then submit again."
    return True, None


def _record(mission, debrief):
    """Store a debrief and update the mission's best score, completion and attempt count."""
    st.session_state[DEBRIEF_KEY] = debrief
    st.session_state[NOTICE_KEY] = None
    st.session_state[ATTEMPTS_KEY][mission.id] += 1
    best = st.session_state[BEST_KEY][mission.id]
    st.session_state[BEST_KEY][mission.id] = debrief.score if best is None else max(best, debrief.score)
    st.session_state[PASSED_KEY][mission.id] = st.session_state[PASSED_KEY][mission.id] or debrief.passed


def submit():
    """Button callback: score the steady operating point of the active mission."""
    mission = active()
    ok, reason = ready_to_score()
    if not ok:
        st.session_state[NOTICE_KEY] = reason
        return
    _record(mission, mission.evaluate(MISSION.design_inputs(), MISSION.throttle_percent()))


def diagnosis_result():
    """Return the steady CycleResult of the current diagnosis test engine."""
    return steady_point(*diagnosis.faulty_engine(st.session_state[FAULT_KEY]))


def submit_guess():
    """Button callback: check the component picked for the Engine Diagnosis."""
    mission = active()
    ok, reason = ready_to_score()
    if not ok:
        st.session_state[NOTICE_KEY] = reason
        return
    st.session_state[NOTICE_KEY] = None
    fault = st.session_state[FAULT_KEY]
    guess = st.session_state.get(GUESS_WIDGET_KEY)
    if guess is None:
        st.session_state[NOTICE_KEY] = "Pick a component first."
        return
    guesses = st.session_state[GUESSES_KEY] + [guess]
    st.session_state[GUESSES_KEY] = guesses
    result = diagnosis_result()
    if guess == fault.component:
        _record(mission, diagnosis.debrief(fault, guesses, result))
    else:
        wrong = sum(1 for item in guesses if item != fault.component)
        st.session_state[HINTS_KEY] = st.session_state[HINTS_KEY] + [diagnosis.hint(fault, result, guess, wrong)]


def debrief():
    """Return the latest Debrief for the active mission, or None."""
    return st.session_state[DEBRIEF_KEY]


def notice():
    """Return the latest reason a submit could not be scored, or None."""
    return st.session_state[NOTICE_KEY]


def diagnosis_hints():
    """Return the hints shown so far for the current test engine."""
    return st.session_state[HINTS_KEY]


def diagnosis_guesses():
    """Return the components guessed so far for the current test engine."""
    return st.session_state[GUESSES_KEY]
