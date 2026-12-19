"""Free Play mode (SPEC 8.4 and 18.3): every control unlocked.

The engine and its live charts are the main area, the controls are in the side panel, and
the steady operating point is below in tabs. The engine spools toward each new throttle
setting (quasi-steady first-order lag, SPEC 5), animated in the browser. RUN TIME HISTORY
plays the scripted idle -> max -> cruise run on the engine and plots it; "Save as case"
stores the setup for the Comparison Lab. This page's controls are the current engine
(ui/current_engine.py).
"""

import streamlit as st

from ui import content, controls, cost_view, engine_view, shell, state

words = content.sections("free_play", "engineer")
st.title(words["title"])
st.caption(words["caption"])

bench = state.FREE_PLAY
main, side = shell.workspace()
with side:
    design = controls.render_engine_controls(bench)
with main:
    throttle = controls.render_console(bench, design)
    running = bench.is_running()
    engine_view.render_engine_component(bench, design, throttle, running, key="engine_free_play")
with side:
    engine_view.render_exploded_toggle("engineer")
    engine_view.render_part_picker("engineer", "free_play", design)
engine_view.render_subsystems("engineer")


def save_case(result):
    """Draw the "Save as case" tab."""
    controls.render_save_case(design, throttle, result)


history = [("Time history", lambda result: engine_view.render_time_history(bench, design))] if bench.show_time_history() else []
point = engine_view.render_operating_point(design, throttle, running, first=history,
                                           last=[("Cost and CO\u2082", cost_view.render_engineer_costs), ("Save case", save_case)])
if point is None:
    save_case(None)
