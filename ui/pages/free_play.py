"""Free Play mode (SPEC 8.4): every control unlocked.

The engine spools toward each new throttle setting (quasi-steady first-order lag,
SPEC 5), animated in the browser. RUN TIME HISTORY plays the scripted idle -> max ->
cruise run on the engine and plots it; SAVE AS CASE stores the setup for the
Comparison Lab.
"""

import streamlit as st

from ui import content, controls, cost_view, engine_view, state

words = content.sections("free_play", "engineer")
st.title(words["title"])
st.caption(words["caption"])

bench = state.FREE_PLAY
design = controls.render_sidebar_controls(bench)
throttle = controls.render_console(bench, design)
running = bench.is_running()
engine_view.render_exploded_toggle("engineer")
engine_view.render_engine_component(bench, design, throttle, running, key="engine_free_play")
engine_view.render_part_picker("engineer", "free_play", design)
engine_view.render_subsystems("engineer")
if bench.show_time_history():
    engine_view.render_time_history(bench, design)
result = engine_view.render_operating_point(design, throttle, running)
cost_view.render_engineer_costs(result)
controls.render_save_case(design, throttle, result)
