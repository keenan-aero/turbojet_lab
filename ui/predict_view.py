"""Predict Then Verify, an Engineer mission on the Missions page (SPEC 15.5).

A random question gives one component's inputs; the player enters a hand-calculated
T3, w_c, T5 or V6, and the model (game/predict.py, thermo.components) checks it
within 1 %. The worked solution opens after a check. Three right answers complete
the mission; progress is kept in session state with the other missions.
"""

import random

import streamlit as st

from game import predict
from ui import content, layout, shell, theme

MISSION_ID = "predict"
STATE = "tc_predict"  # {"question", "number", "checked", "ok", "error", "right", "kind"}


def words():
    """Return the Predict Then Verify words (content/engineer/predict.md)."""
    return content.sections("predict", "engineer")


def new_question():
    """Button callback: draw a new random question (of the chosen type)."""
    state = st.session_state.setdefault(STATE, {"right": 0, "number": 0, "kind": None})
    kind = st.session_state.get("predict_kind")
    kind = None if kind in (None, "any") else kind
    state.update(question=predict.new_question(kind, random.Random()), number=state["number"] + 1, checked=False,
                 ok=None, error=None)


def _check():
    state = st.session_state[STATE]
    value = st.session_state.get(f"predict_answer_{state['number']}")
    if value is None:
        return
    question = state["question"]
    ok = predict.check(question, value)
    state.update(checked=True, ok=ok, error=predict.relative_error(question, value))
    if ok:
        state["right"] += 1


def progress():
    """Return (right answers, passed)."""
    right = st.session_state.get(STATE, {}).get("right", 0)
    return right, right >= predict.PASS_COUNT


def start():
    """Select-screen callback: open the mission with a fresh question."""
    from ui import mission_state

    st.session_state[mission_state.ACTIVE_KEY] = MISSION_ID
    new_question()


def render_card():
    """Draw this mission's card on the Engineer mission-select screen."""
    w = words()
    right, passed = progress()
    if passed:
        status, kind = f"Completed: {right} right answers", layout.DONE
    elif right:
        status, kind = f"In progress: {right} of {predict.PASS_COUNT} right", layout.TRIED
    else:
        status, kind = "Not attempted", layout.NEW
    layout.mission_card("predict", f"7. {w['title']}", w["tagline"], status, kind, "Play again" if right else "Start mission",
                        "start_predict", start, icon=":material/calculate:")


def render():
    """Draw the question, the answer box, the check and the worked solution."""
    from ui import mission_state

    w = words()
    state = st.session_state.setdefault(STATE, {"right": 0, "number": 0, "kind": None})
    if state.get("question") is None:
        new_question()
    question = state["question"]
    st.button("Back to mission select", key="btn_leave", on_click=mission_state.leave,
              **theme.button_icon(":material/arrow_back:"))
    st.title(f"Mission 7: {w['title']}")
    main, side = shell.workspace(first=True)
    with side:
        st.markdown(content.fill(w["intro"], {"count": predict.PASS_COUNT}))
        right, _ = progress()
        st.progress(min(right / predict.PASS_COUNT, 1.0), text=content.fill(w["progress"], {"right": right, "count": predict.PASS_COUNT}))
        st.radio(w["kind_label"], ("any",) + predict.KINDS, key="predict_kind", on_change=new_question,
                 format_func=lambda kind: w["kind.any"] if kind == "any" else kind)
    with main:
        with st.container(border=True):
            st.markdown(f"**{w['asked.' + question.kind]}**")
            st.markdown(f"**{w['givens']}**")
            st.latex(r",\quad ".join(f"{symbol} = {value:g}\\ \\mathrm{{{units}}}" if units != "-" else f"{symbol} = {value:g}"
                                     for symbol, value, units in question.givens))
            st.number_input(f"{w['answer']} [{question.units}]", value=None, format="%.3f",
                            key=f"predict_answer_{state['number']}")
            left, right_column = st.columns(2)
            left.button(w["check"], key="predict_check", type="primary", on_click=_check, **theme.stretch_button())
            right_column.button(w["new"], key="predict_new", on_click=new_question, **theme.stretch_button())
        if state.get("checked"):
            values = {"error": f"{100.0 * state['error']:.2f}", "answer": f"{question.answer:.3f} {question.units}"}
            if state["ok"]:
                st.success(content.fill(w["right"], values), icon=":material/task_alt:")
            else:
                st.warning(content.fill(w["wrong"], values), icon=":material/calculate:")
            with st.expander(w["solution"], expanded=True):
                for latex, meaning in question.steps:
                    st.latex(latex)
                    st.caption(meaning)
