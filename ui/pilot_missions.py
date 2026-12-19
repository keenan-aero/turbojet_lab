"""The Pilot missions (SPEC 14.4 and 15.5): guided Takeoff, Hot Day and Cruise, and Station Detective.

Takeoff, Hot Day and Cruise are the Engineer missions with the same scoring
(game/missions.py: the same evaluators and SciPy optima). Only the words change: a
plain briefing, hints on request, the controls the mission allows with plain labels,
and a debrief that says in plain language what was met and why, with the engineer's
tables one click away. Station Detective asks the player to put scrambled
temperature and pressure readings back on the parts of the engine, checked against
the live model at the Fly the Engine settings.
"""

import random
from dataclasses import asdict

import streamlit as st

from game import failures, station_detective
from game.missions import (
    CRUISE_ALTITUDE,
    CRUISE_MIN_THRUST,
    CRUISE_SPEED,
    HOT_DAY_OFFSET,
    MISSIONS_BY_ID,
    TAKEOFF_THRUST,
    steady_point,
)
from thermo import EngineInputs
from thermo.constants import INPUT_RANGES
from ui import content, controls, engine_diagram, engine_view, level_missions, levels, mission_state, mission_view
from ui import budget_view, current_engine, parts, shell, tc_component, theme
from ui.state import CONTROL_DEFAULTS, FREE_PLAY, INPUT_DEFAULTS, MISSION

LEVEL = levels.PILOT
GUIDED = ("takeoff", "hot_day", "cruise")
MISSIONS = GUIDED + ("station_detective", "what_went_wrong", "budget")
HINTS = 2  # hints per mission
GUIDED_STATE = "tc_pilot_guided"  # {"hints", "debrief", "notice"}
DETECTIVE = "tc_detective"  # {"round", "design", "throttle", "deck", "marks", "seq", "hints"}
WRONG = "tc_wrong"  # {"case", "answers", "done"}: What Went Wrong? (SPEC 14.8)
WRONG_PICK = "wrong_pick"
BUDGET = "tc_pilot_budget"  # (passed, message) of the latest check
WRONG_POINTS = (100.0, 60.0, 30.0, 10.0)  # score for the right answer on the first, second, third, fourth try
STATION_ROWS = (("2", "into the compressor"), ("3", "out of the compressor"), ("4", "into the turbine"),
                ("5", "out of the turbine"), ("6", "leaving the nozzle"))
SLIDER_STEPS = {"r_p": (0.5, "%.1f"), "T4": (10.0, "%.0f")}


def words():
    """Return the Pilot mission words (content/pilot/missions.md)."""
    return content.sections("missions", LEVEL)


# --- Guided missions (Takeoff, Hot Day, Cruise) -----------------------------------------------------------


def _set_up_guided(key):
    MISSION.reset(MISSIONS_BY_ID[key].start_controls())
    st.session_state[GUIDED_STATE] = {"hints": 0, "debrief": None, "notice": None}


def _more_hint():
    state = st.session_state.setdefault(GUIDED_STATE, {"hints": 0, "debrief": None, "notice": None})
    state["hints"] = min(state["hints"] + 1, HINTS)


def _submit(key):
    """Score my engine: the same steady-point scoring as the Engineer mission."""
    state = st.session_state.setdefault(GUIDED_STATE, {"hints": 0, "debrief": None, "notice": None})
    ok, reason = mission_state.ready_to_score()
    if not ok:
        state["notice"] = reason
        return
    mission = MISSIONS_BY_ID[key]
    debrief = mission.evaluate(MISSION.design_inputs(), MISSION.throttle_percent())
    state.update(debrief=debrief, notice=None)
    level_missions.record(LEVEL, key, debrief.passed, score=debrief.score)


def briefing_values():
    """Return the numbers the Pilot briefings quote (the Engineer missions' targets)."""
    return {"target": f"{TAKEOFF_THRUST:g}", "offset": f"{HOT_DAY_OFFSET:g}", "altitude": f"{CRUISE_ALTITUDE:,.0f}",
            "speed": f"{CRUISE_SPEED:g}", "minimum": f"{CRUISE_MIN_THRUST:g}"}


def render_plain_debrief(key, debrief):
    """Draw a debrief for a non-engineer: the outcome, each requirement in words, why, and the details."""
    w = words()
    with st.container(border=True):
        st.subheader(w["debrief.title"])
        if debrief.passed:
            st.success(content.fill(w["debrief.passed"], {"score": f"{debrief.score:.0f}"}), icon=":material/task_alt:")
        else:
            st.warning(content.fill(w["debrief.failed"], {"score": f"{debrief.score:.0f}"}), icon=":material/replay:")
        for criterion in debrief.criteria:
            mark = w["debrief.met"] if criterion.met else w["debrief.missed"]
            st.markdown(f"- **{criterion.name}**: you got {criterion.achieved}; the requirement is "
                        f"{criterion.required}. **{mark}.**")
        st.markdown(content.render(w[f"{key}.why"], LEVEL), unsafe_allow_html=True)
        with st.expander(w["debrief.details"]):
            mission_view.render_debrief(debrief)


def render_guided(key):
    """Draw a guided mission (Takeoff, Hot Day or Cruise): briefing, hints, controls and debrief."""
    w = words()
    mission = MISSIONS_BY_ID[key]
    state = st.session_state.setdefault(GUIDED_STATE, {"hints": 0, "debrief": None, "notice": None})
    locked = frozenset(CONTROL_DEFAULTS) - mission.allowed
    main, side = shell.workspace(first=True)
    with side:
        st.markdown(content.render(w[f"{key}.briefing"], LEVEL, briefing_values()), unsafe_allow_html=True)
        st.markdown(f"**{w['controls.title']}**")
        for name in ("r_p", "T4"):
            if name in mission.unlocked:
                step, number_format = SLIDER_STEPS[name]
                low, high = INPUT_RANGES[name]
                st.slider(w[f"controls.{name}"], float(low), float(high), step=step, format=number_format,
                          key=MISSION.control_key(name))
        st.button(w["submit"], key="pilot_submit", type="primary", on_click=_submit, args=(key,),
                  **theme.button_icon(":material/fact_check:"))
        if state["notice"]:
            st.info(state["notice"], icon=":material/hourglass_top:")
        _render_hints(w, key, state["hints"], "pilot_hint", _more_hint)
    with main:
        with st.container():  # always there, so a debrief never makes Streamlit replace the engine's frame
            if state["debrief"] is not None and state["debrief"].mission_id == key:
                render_plain_debrief(key, state["debrief"])
        design, _ = mission.enforce(MISSION.design_inputs(), MISSION.throttle_percent())
        throttle = controls.render_console(MISSION, design, locked, on_reset=lambda: _set_up_guided(key),
                                           allow_time_history=False, level=LEVEL)
        design, throttle = mission.enforce(MISSION.design_inputs(), throttle)
        engine_view.render_engine_component(MISSION, design, throttle, MISSION.is_running(), level=LEVEL,
                                            key="engine_pilot_mission")


def _render_hints(w, mission, shown, button_key, on_click):
    """Draw the hints asked for so far and the button for the next one."""
    for number in range(1, shown + 1):
        st.info(content.render(w[f"{mission}.hint.{number}"], LEVEL), icon=":material/lightbulb:")
    if shown < HINTS:
        st.button(w["hint.button"] if shown == 0 else w["hint.more"], key=button_key, on_click=on_click,
                  **theme.button_icon(":material/lightbulb:"))


# --- Station Detective --------------------------------------------------------------------------------------


def _live_point():
    """Return (design, throttle) of the Fly the Engine bench at the Pilot level."""
    return current_engine.design(LEVEL), FREE_PLAY.throttle_percent()


def set_up_detective(round_number=None):
    """Start a Station Detective round: a new engine point and a shuffled deck of readings."""
    old = st.session_state.get(DETECTIVE, {})
    design, throttle = _live_point()
    number = old.get("round", 0) + 1 if round_number is None else round_number
    result = steady_point(design, throttle)
    st.session_state[DETECTIVE] = {
        "round": number, "design": asdict(design), "throttle": throttle,
        "deck": station_detective.cards(result, random.Random()), "marks": None, "seq": 0, "hints": 0,
    }


def _detective_result(state):
    return steady_point(EngineInputs(**state["design"]), state["throttle"])


def on_detective_event(event):
    """Check from the board: compare every reading with the model."""
    state = st.session_state.get(DETECTIVE)
    if not state or event.get("event") != "check" or event.get("round") != state["round"]:
        return
    marks = station_detective.check(event.get("placed") or {}, state["deck"], _detective_result(state))
    state["marks"] = marks
    state["seq"] += 1
    level_missions.record(LEVEL, "station_detective", station_detective.solved(marks),
                          score=100.0 * sum(marks.values()) / len(marks))
    st.session_state[DETECTIVE] = state


def detective_payload(state):
    """The Station Detective board for the drag-and-drop component."""
    w = words()
    columns = [{"id": part, "label": parts.names(part, LEVEL)[0]} for part in station_detective.PARTS]
    rows = [{"id": kind, "label": w[f"station_detective.row.{kind}"]} for kind in station_detective.KINDS]
    slots = [{"id": f"{kind}:{part}", "group": kind, "accepts": [kind],
              "label": f"{w['station_detective.row.' + kind]} {parts.names(part, LEVEL)[0]}", "hint": "?"}
             for kind in station_detective.KINDS for part in station_detective.PARTS]
    pieces = [{"id": card["id"], "kind": card["kind"], "name": card["label"], "label": card["label"], "icon": "",
               "show_label": True} for card in state["deck"]]
    marks = state["marks"]
    result = None
    if marks is not None:
        result = {"state": "correct" if station_detective.solved(marks) else "wrong", "marks": marks,
                  "seq": state["seq"]}
    return {
        "board": "detective", "round": state["round"], "layout": "grid", "colors": engine_diagram.theme_colors(),
        "caption": "", "columns": columns, "rows": rows, "slots": slots, "pieces": pieces, "action": "check",
        "result": result,
        "words": {"tray": w["station_detective.tray"], "action": w["station_detective.check"],
                  "reset": w["station_detective.reset"], "empty": "empty", "picked": "{piece}: now pick a spot.",
                  "placed": "{piece} is in {spot}.", "not_here": "That reading does not go there."},
    }


def _detective_hint():
    state = st.session_state.get(DETECTIVE)
    if state:
        state["hints"] = min(state["hints"] + 1, HINTS)


def render_detective():
    """Draw Station Detective: the briefing, hints, the board and the result."""
    w = words()
    state = st.session_state.get(DETECTIVE)
    if state is None:
        set_up_detective()
        state = st.session_state[DETECTIVE]
    main, side = shell.workspace(first=True)
    with side:
        st.markdown(content.render(w["station_detective.briefing"], LEVEL), unsafe_allow_html=True)
        marks = state["marks"]
        if marks is not None:
            if station_detective.solved(marks):
                st.success(w["station_detective.solved"], icon=":material/task_alt:")
            else:
                st.info(content.fill(w["station_detective.partly"], {"right": sum(marks.values()), "total": len(marks)}),
                        icon=":material/search:")
        _render_hints(w, "station_detective", state["hints"], "detective_hint", _detective_hint)
        st.button(w["station_detective.new"], key="detective_new", on_click=set_up_detective,
                  **theme.button_icon(":material/autorenew:"))
        st.caption(w["station_detective.note"])
    with main:
        tc_component.show("slots", detective_payload(state), "board_detective", on_detective_event)


# --- What Went Wrong? (SPEC 14.8) -----------------------------------------------------------------------------------


def set_up_wrong():
    """Hide a new failure in the Pilot's standard engine."""
    design = levels.level_design(EngineInputs(**INPUT_DEFAULTS), LEVEL)
    st.session_state[WRONG] = {"case": failures.new_case(design, random.Random()), "answers": [], "done": False}


def _check_wrong():
    state = st.session_state[WRONG]
    answer = st.session_state.get(WRONG_PICK)
    if answer is None or state["done"]:
        return
    state["answers"] = state["answers"] + [answer]
    if failures.check(state["case"], answer):
        state["done"] = True
        tries = len(state["answers"])
        score = WRONG_POINTS[min(tries, len(WRONG_POINTS)) - 1]
        level_missions.record(LEVEL, "what_went_wrong", True, score=score)


def readings_table(case):
    """The station readings before and after the failure, with plain names."""
    rows = []
    for station, name in STATION_ROWS:
        before, after = case.healthy.stations[station], case.faulty.stations[station]
        rows.append({"Station": f"{station}: {name}", "T before [K]": round(before.T), "T after [K]": round(after.T),
                     "P before [kPa]": round(before.P), "P after [kPa]": round(after.P)})
    thrust = (case.healthy.performance.thrust / 1000.0, case.faulty.performance.thrust / 1000.0)
    return rows, thrust


def render_wrong():
    """Draw What Went Wrong?: the readings before and after, the choices, hints and debrief."""
    w = words()
    state = st.session_state.get(WRONG)
    if state is None:
        set_up_wrong()
        state = st.session_state[WRONG]
    case = state["case"]
    rows, thrust = readings_table(case)
    labels = {key: w[f"what_went_wrong.choice.{key}"] for key in failures.WHAT_WENT_WRONG}
    main, side = shell.workspace(first=True)
    with side:
        st.markdown(content.render(w["what_went_wrong.briefing"], LEVEL), unsafe_allow_html=True)
        st.radio(w["what_went_wrong.question"], case.choices, format_func=labels.get, key=WRONG_PICK, index=None,
                 disabled=state["done"])
        with theme.button_row("wrong_actions"):
            st.button(w["what_went_wrong.check"], key="wrong_check", type="primary", on_click=_check_wrong,
                      disabled=state["done"], **theme.button_icon(":material/search:"))
            st.button(w["what_went_wrong.new"], key="wrong_new", on_click=set_up_wrong, **theme.button_icon(":material/autorenew:"))
        for answer in [answer for answer in state["answers"] if answer != case.failure]:
            st.warning(content.fill(w["what_went_wrong.not_it"], {"name": labels[answer]}) + " "
                       + w[f"what_went_wrong.hint.{case.failure}"], icon=":material/lightbulb:")
    with main:
        columns = st.columns(2)
        columns[0].metric(w["what_went_wrong.before"], f"{thrust[0]:.1f} kN")
        columns[1].metric(w["what_went_wrong.after"], f"{thrust[1]:.1f} kN", f"{thrust[1] - thrust[0]:+.1f} kN")
        st.dataframe(rows, hide_index=True)
        if state["done"]:
            tries = len(state["answers"])
            score = WRONG_POINTS[min(tries, len(WRONG_POINTS)) - 1]
            st.success(content.fill(w["what_went_wrong.right"], {"name": labels[case.failure], "score": f"{score:.0f}"}),
                       icon=":material/task_alt:")
            st.markdown(content.render(w[f"what_went_wrong.debrief.{case.failure}"], LEVEL), unsafe_allow_html=True)


# --- The page ---------------------------------------------------------------------------------------------------

SET_UPS = {key: (lambda key=key: _set_up_guided(key)) for key in GUIDED}
SET_UPS["station_detective"] = set_up_detective
SET_UPS["what_went_wrong"] = set_up_wrong
SET_UPS["budget"] = lambda: st.session_state.update({BUDGET: None})


def render():
    """Draw the Pilot Missions page: the select screen, or the mission being played."""
    key = level_missions.active(LEVEL)
    if key not in MISSIONS:
        level_missions.render_select(LEVEL, MISSIONS, SET_UPS)
        return
    level_missions.back_button(LEVEL, MISSION.shut_down_engine)
    st.title(words()[f"{key}.title"])
    if key == "station_detective":
        render_detective()
    elif key == "what_went_wrong":
        render_wrong()
    elif key == "budget":
        def on_result(passed, message, outcome):
            st.session_state[BUDGET] = (passed, message)
            level_missions.record(LEVEL, "budget", passed, score=100.0 if passed else 0.0)

        budget_view.render_mission(LEVEL, on_result, st.session_state.get(BUDGET))
    else:
        render_guided(key)
