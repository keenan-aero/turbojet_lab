"""Free Play mode (SPEC 8.4): every control unlocked.

The engine spools toward each new throttle setting (quasi-steady first-order lag,
SPEC 5), animated in the browser. RUN TIME HISTORY plays the scripted idle -> max ->
cruise run on the engine and plots it; SAVE AS CASE stores the setup for the
Comparison Lab.
"""

import streamlit as st

from ui import controls, engine_view, state

st.title("Free Play")
st.caption(
    "Every control is unlocked. Start the engine, then move any control: the engine spools to the new "
    "operating point, and the diagrams and tables update immediately."
)

bench = state.FREE_PLAY
design = controls.render_sidebar_controls(bench)
throttle = controls.render_console(bench, design)
running = bench.is_running()
engine_view.render_engine_component(bench, design, throttle, running)
if bench.show_time_history():
    engine_view.render_time_history(bench, design)
result = engine_view.render_operating_point(design, throttle, running)
controls.render_save_case(design, throttle, result)
