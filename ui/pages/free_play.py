"""Free Play mode (SPEC 8.4): every control unlocked.

Phase 3: steady operating point at the throttle setting. The scripted "Run time
history" and the animated spool-up arrive in Phase 4.
"""

import streamlit as st

from ui import controls, engine_view, state

st.title("Free Play")
st.caption(
    "Every control is unlocked. Start the engine, then move any slider: the gauges, diagrams and tables "
    "update immediately. The engine sits at the steady operating point for the throttle setting."
)

design = controls.render_sidebar_controls()
throttle = controls.render_console(design)
result = engine_view.render_engine_view(design, throttle, state.is_running())
controls.render_save_case(design, throttle, result)
