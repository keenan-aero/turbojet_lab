"""Timed Failure Diagnosis, an Engineer mission on the Missions page (SPEC 14.8).

The Engine Diagnosis machinery (game/diagnosis.py) builds a test engine with one
degraded component; the player finds it from the station table, the ideal points and
the T-s diagram, against the clock. The score is the diagnosis's points for the guess
(100, 70, 45, 25, 10) times a time factor: 1 up to 60 s, falling linearly to 0.5 at
180 s and staying there. A score of 50 or more passes. The best score and best time
are kept in session state with the other missions.
"""

import random
import time

import streamlit as st

from game import diagnosis
from game.missions import steady_point
from ui import content, engine_view, layout, plots, shell, theme

MISSION_ID = "timed_diagnosis"
STATE = "tc_timed"  # {"fault", "started", "guesses", "hints", "done", "elapsed", "score", "best", "best_time"}
GUESS_KEY = "timed_guess"
FULL_TIME = 60.0  # s, full points up to this time
HALF_TIME = 180.0  # s, the time factor reaches 0.5 here
MIN_FACTOR = 0.5  # -
PASS_SCORE = 50.0  # points
CARD_NUMBER = 8


def words():
    """Return the Timed Failure Diagnosis words (content/engineer/timed.md)."""
    return content.sections("timed", "engineer")


def time_factor(seconds):
    """Return the time factor [-]: 1 to 60 s, linear to 0.5 at 180 s, then 0.5."""
    if seconds <= FULL_TIME:
        return 1.0
    if seconds >= HALF_TIME:
        return MIN_FACTOR
    return 1.0 - (1.0 - MIN_FACTOR) * (seconds - FULL_TIME) / (HALF_TIME - FULL_TIME)


def score(guess_number, seconds):
    """Return the score for a correct identification on a guess after a time [points]."""
    return diagnosis.guess_points(guess_number) * time_factor(seconds)


def _state():
    return st.session_state.setdefault(STATE, {"best": None, "best_time": None, "attempts": 0})


def new_engine():
    """Draw a new test engine and start the clock."""
    state = _state()
    state.update(fault=diagnosis.random_fault(random.Random()), started=time.time(), guesses=[], hints=[],
                 done=False, elapsed=None, score=None)


def start():
    """Select-screen callback: open the mission with a fresh engine."""
    from ui import mission_state

    st.session_state[mission_state.ACTIVE_KEY] = MISSION_ID
    new_engine()


def leave():
    """Back to the select screen."""
    from ui import mission_state

    st.session_state[mission_state.ACTIVE_KEY] = None


def result():
    """The test engine's steady operating point."""
    return steady_point(*diagnosis.faulty_engine(_state()["fault"]))


def submit(now=None):
    """Button callback: check the guess; a right one stops the clock and scores."""
    state = _state()
    guess = st.session_state.get(GUESS_KEY)
    if guess is None or state.get("done"):
        return
    now = time.time() if now is None else now
    state["guesses"] = state["guesses"] + [guess]
    fault = state["fault"]
    if guess == fault.component:
        elapsed = now - state["started"]
        points = score(len(state["guesses"]), elapsed)
        state.update(done=True, elapsed=elapsed, score=points, attempts=state["attempts"] + 1)
        if state["best"] is None or points > state["best"]:
            state["best"] = points
        if state["best_time"] is None or elapsed < state["best_time"]:
            state["best_time"] = elapsed
    else:
        wrong = sum(1 for item in state["guesses"] if item != fault.component)
        state["hints"] = state["hints"] + [diagnosis.hint(fault, result(), guess, wrong)]


def progress():
    """Return (best score or None, passed)."""
    best = st.session_state.get(STATE, {}).get("best")
    return best, best is not None and best >= PASS_SCORE


def render_card():
    """Draw this mission's card on the Engineer mission-select screen."""
    w = words()
    best, passed = progress()
    if passed:
        fastest = st.session_state[STATE]["best_time"]
        status, kind = f"Completed: best score {best:.0f} / 100, fastest {fastest:.0f} s", layout.DONE
    elif best is not None:
        status, kind = f"Not passed yet: best score {best:.0f} / 100", layout.TRIED
    else:
        status, kind = "Not attempted", layout.NEW
    layout.mission_card("timed", f"{CARD_NUMBER}. {w['title']}", w["tagline"], status, kind,
                        "Play again" if best is not None else "Start mission", "start_timed", start, icon=":material/timer:")


def render():
    """Draw the timed diagnosis: the readings, the guess, hints and the debrief."""
    w = words()
    state = _state()
    if "fault" not in state:
        new_engine()
    st.button("\u2190 All missions", key="timed_back", on_click=leave)
    st.title(w["title"])
    readings = result()
    main, side = shell.workspace(first=True)
    with side:
        st.markdown(content.render(w["briefing"], "engineer"), unsafe_allow_html=True)
        running = time.time() - state["started"] if not state["done"] else state["elapsed"]
        with st.container(key="kb_key_clock"):
            st.metric("Clock", f"{running:.0f} s", help=w["clock_help"])
        st.radio(w["question"], diagnosis.COMPONENTS, key=GUESS_KEY, index=None, disabled=state["done"])
        st.button(w["submit"], key="timed_submit", type="primary", on_click=submit, disabled=state["done"],
                  **theme.button_icon(":material/troubleshoot:"))
        for number, hint in enumerate(state["hints"], start=1):
            st.warning(f"**WRONG GUESS {number}**: {hint}", icon=":material/lightbulb:")
        if state["done"]:
            st.button(w["new"], key="timed_new", on_click=new_engine, **theme.button_icon(":material/autorenew:"))
    with main:
        if state["done"]:
            values = {"seconds": f"{state['elapsed']:.0f}", "guesses": len(state["guesses"]),
                      "factor": f"{time_factor(state['elapsed']):.2f}", "score": f"{state['score']:.0f}"}
            if state["score"] >= PASS_SCORE:
                st.success(content.fill(w["passed"], values), icon=":material/task_alt:")
            else:
                st.warning(content.fill(w["slow"], values), icon=":material/timer:")
            from ui import mission_view

            mission_view.render_debrief(diagnosis.debrief(state["fault"], state["guesses"], readings))
        theme.show_table(plots.station_table(readings))
        theme.show_table(plots.ideal_point_table(readings))
        theme.show_plotly(plots.ts_diagram(readings), key="timed_ts")
        engine_view.render_warnings(readings)
