"""Mission screens (SPEC 8.5): mission select, briefing, scoring and debrief.

The page layout is: briefing, the mission's controls (locked ones greyed out), the
animated engine, the scoring panel with its debrief, then the usual instruments for
the steady operating point. Engine Diagnosis hides the component table, the energy
flow and the Advanced efficiencies, because they would give the answer away.
"""

import pandas as pd
import streamlit as st

from game import diagnosis
from game.missions import MISSIONS
from ui import (budget_view, controls, engine_diagram, engine_view, flight_missions, layout, mission_state, predict_view, shell, theme,
                timed_diagnosis)
from ui.state import CONTROL_DEFAULTS, MISSION

CONTROL_LABELS = {
    "r_p": "compressor pressure ratio",
    "T4": "maximum turbine inlet temperature",
    "throttle": "throttle",
    "tau": "spool time constant (no effect on the score)",
}


def render_select():
    """Draw the mission-select screen with each mission's completion status and best score."""
    st.title("Missions")
    st.caption(
        "Six test-cell missions, scored only on engineering criteria against the best the engine can do (found with "
        "SciPy), plus Predict Then Verify (a hand-calculation check) and Timed Failure Diagnosis. Each operating "
        "mission scores the steady "
        "operating point after the spool-up has settled. Best scores are kept for this browser session."
    )
    done = mission_state.completed_count()
    st.progress(done / len(MISSIONS), text=f"{done} of {len(MISSIONS)} missions completed")
    with layout.grid("missions"):
        for mission in MISSIONS:
            attempts, best, passed = mission_state.progress(mission.id)
            if passed:
                status, kind = f"Completed: best score {best:.0f} / 100", layout.DONE
            elif attempts:
                status, kind = f"Not passed yet: best score {best:.0f} / 100", layout.TRIED
            else:
                status, kind = "Not attempted", layout.NEW
            layout.mission_card(mission.id, f"{mission.number}. {mission.title}", mission.tagline, status, kind,
                                "Play again" if attempts else "Start mission", f"start_{mission.id}",
                                mission_state.start, (mission.id,), ":material/flag:")
        predict_view.render_card()
        timed_diagnosis.render_card()
        budget_view.render_card()
    flight_missions.render_cards("engineer")


def _render_briefing(mission):
    """Draw the briefing: task, objectives, completion rule, unlocked controls and the physics hint."""
    left, right = st.columns([3, 2], gap="medium")
    with left:
        st.markdown(mission.briefing)
        st.markdown("**Objectives**\n" + "\n".join(f"- {line}" for line in mission.objectives))
    with right:
        st.markdown(f"**To complete the mission:** {mission.pass_rule}")
        unlocked = sorted(mission.allowed, key=list(CONTROL_LABELS).index)
        st.caption("You can change: " + ", ".join(CONTROL_LABELS[name] for name in unlocked) + ". Everything else is locked.")
        with st.popover("Physics hint"):
            st.markdown(mission.hint)
        attempts, best, passed = mission_state.progress(mission.id)
        if attempts:
            st.caption(f"Attempts: {attempts}. Best score: {best:.1f} / 100." + (" Completed." if passed else ""))


def render_debrief(debrief):
    """Draw a debrief: outcome, what was achieved, the criteria, the score breakdown and the explanation."""
    with st.container(border=True):
        st.subheader("Debrief")
        if debrief.passed:
            st.success(f"**MISSION COMPLETE**: score {debrief.score:.1f} / 100", icon=":material/task_alt:")
        else:
            st.error(f"**NOT PASSED**: score {debrief.score:.1f} / 100", icon=":material/cancel:")
        st.markdown(f"**Achieved:** {debrief.summary}")
        criteria = pd.DataFrame(
            [
                {"Requirement": c.name, "Achieved": c.achieved, "Required": c.required, "Met": "MET" if c.met else "NOT MET"}
                for c in debrief.criteria
            ]
        ).set_index("Requirement")
        theme.show_table(criteria)
        breakdown = pd.DataFrame(
            [
                {"Score item": item.name, "Points": round(item.points, 1), "Out of": item.max_points, "How": item.basis}
                for item in debrief.breakdown
            ]
        ).set_index("Score item")
        theme.show_table(breakdown)
        st.markdown(f"**Why:** {debrief.explanation}")


def _render_operate_scoring():
    """Draw the submit button and any notice (the debrief goes above the engine)."""
    st.button(
        "SUBMIT FOR SCORING",
        key="btn_submit",
        type="primary",
        on_click=mission_state.submit,
        help="Scores the steady operating point; the engine must be running and settled.",
        **theme.button_icon(":material/fact_check:"),
    )
    if mission_state.notice():
        st.info(mission_state.notice(), icon=":material/hourglass_top:")


def _render_diagnosis_scoring():
    """Draw the component picker, hints after wrong guesses, and the button for a new engine once solved."""
    solved = mission_state.debrief() is not None
    st.radio(
        "Which component is degraded?",
        diagnosis.COMPONENTS,
        key=mission_state.GUESS_WIDGET_KEY,
        index=None,
        disabled=solved,
    )
    st.button(
        "SUBMIT DIAGNOSIS",
        key="btn_diagnose",
        type="primary",
        on_click=mission_state.submit_guess,
        disabled=solved,
        **theme.button_icon(":material/troubleshoot:"),
    )
    if mission_state.notice():
        st.info(mission_state.notice(), icon=":material/hourglass_top:")
    for number, hint in enumerate(mission_state.diagnosis_hints(), start=1):
        st.warning(f"**WRONG GUESS {number}**: {hint}", icon=":material/lightbulb:")
    if solved:
        st.button("NEW TEST ENGINE", key="btn_new_engine", on_click=mission_state.restart,
                  help="Draws a new random fault.", **theme.button_icon(":material/autorenew:"))


def render_mission(mission):
    """Draw a mission: briefing, locked controls, engine, scoring panel and instruments."""
    st.button("Back to mission select", key="btn_leave", on_click=mission_state.leave,
              **theme.button_icon(":material/arrow_back:"))
    st.title(f"Mission {mission.number}: {mission.title}")
    _render_briefing(mission)

    locked = frozenset(CONTROL_DEFAULTS) - mission.allowed
    show_everything = mission.kind != "diagnose"
    main, side = shell.workspace()
    with side:
        if show_everything:
            _render_operate_scoring()
        else:
            _render_diagnosis_scoring()
        design = controls.render_engine_controls(MISSION, locked, show_advanced=mission.show_advanced)
    with main:
        with st.container():  # always there, so a debrief never makes Streamlit replace the engine's frame
            if mission_state.debrief():
                render_debrief(mission_state.debrief())
        throttle = controls.render_console(MISSION, design, locked, on_reset=mission_state.restart,
                                           allow_time_history=False)
        running = MISSION.is_running()
        hidden = () if show_everything else ("energy",)  # the energy split would hint at the fault, like the Sankey
        engine_view.render_engine_component(MISSION, design, throttle, running,
                                            panels=engine_diagram.panel_list("engineer", hide=hidden))
        engine_view.render_operating_point(design, throttle, running, show_components=show_everything,
                                           show_energy=show_everything)


def render():
    """Draw the Missions page: the select screen, or the mission being played."""
    mission_state.initialize()
    if st.session_state[mission_state.ACTIVE_KEY] == predict_view.MISSION_ID:
        predict_view.render()
        return
    if st.session_state[mission_state.ACTIVE_KEY] == timed_diagnosis.MISSION_ID:
        timed_diagnosis.render()
        return
    if st.session_state[mission_state.ACTIVE_KEY] == budget_view.MISSION_ID:
        budget_view.render_engineer_mission()
        return
    mission = mission_state.active()
    if mission is None:
        render_select()
    else:
        render_mission(mission)
