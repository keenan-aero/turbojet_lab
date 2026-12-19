"""Test Flight (SPEC 17): choose an engine, check its specs, and fly it in a 3D world. Every level.

The engine performance is run_cycle's, tabulated before takeoff; the aircraft is an
illustrative jet with arcade handling (realworld/aircraft.py).
"""

import streamlit as st

from ui import content, flight, flight_engines, levels

LEVEL = levels.current() or levels.ENGINEER

words = flight.words(LEVEL)
st.title(words["title"])
st.markdown(content.render(words["intro"], LEVEL), unsafe_allow_html=True)

with st.container():  # one fixed place above the 3D view, so changes here never make Streamlit replace its frame
    engine = flight_engines.render_choice(LEVEL, words)
    engines, fuel = flight_engines.render_load(words)
    with st.spinner(words["loading"]):
        table = flight.engine_table(engine.design, engine.tau)
        check = flight.takeoff(engine.design, engine.tau, engines, fuel)
    flight_engines.render_specs(engine.design, table, LEVEL, words)
    kind, text = flight_engines.takeoff_text(check, table, engines, fuel, words)
    if kind == "fails":
        st.error(text, icon=":material/block:")
    elif kind == "tight":
        st.warning(text, icon=":material/warning:")
    else:
        st.caption(text)
flight.show(flight.flight_payload(engine.design, engine.tau, engines, fuel, LEVEL, notice=text if kind == "fails" else ""))

with st.expander(words["limits.title"]):
    st.markdown(content.render(words["limits"], LEVEL), unsafe_allow_html=True)
    if LEVEL == levels.ENGINEER:
        st.markdown(flight.citations())
