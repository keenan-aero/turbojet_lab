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

design = controls.render_sidebar_controls()
throttle = controls.render_console(design)
running = state.is_running()
engine_view.render_engine_component(design, throttle, running)
if state.show_time_history():
    engine_view.render_time_history(design)
result = engine_view.render_operating_point(design, throttle, running)
controls.render_save_case(design, throttle, result)
