"""Test Flight (SPEC 17): choose an engine, check its specs, and fly it in a 3D world. Every level.

The engine performance is run_cycle's, tabulated before takeoff; the aircraft is an
illustrative jet with arcade handling (realworld/aircraft.py).
"""

import streamlit as st

from game.flight_missions import LANDING
from ui import content, flight, flight_engines, flight_missions, levels, shell

LEVEL = levels.current() or levels.ENGINEER

words = flight.words(LEVEL)
st.title(words["title"])
st.markdown(content.render(words["intro"], LEVEL), unsafe_allow_html=True)

main, side = shell.workspace("flight", first=True)  # nothing above the 3D view may change in number: Streamlit would replace its frame
with side:
    mission = flight_missions.render_choice(LEVEL)
    engine = flight_engines.render_current(LEVEL, words)
    with st.expander(words["engine.label"]):
        flight_engines.render_choice(LEVEL, words)
    engines, fuel = flight_engines.render_load(words, one_engine=mission == LANDING)
    with st.spinner(words["loading"]):
        table = flight.engine_table(engine.design, engine.tau)
        check = flight.takeoff(engine.design, engine.tau, engines, fuel)
    kind, text = flight_engines.takeoff_text(check, table, engines, fuel, words)
    if kind == "fails":
        st.error(text, icon=":material/block:")
    elif kind == "tight":
        st.warning(text, icon=":material/warning:")
    else:
        st.caption(text)
payload = flight.flight_payload(engine.design, engine.tau, engines, fuel, LEVEL, notice=text if kind == "fails" else "",
                                mission=flight_missions.payload(mission, fuel))
with main:
    flight.show(payload, on_event=flight_missions.on_event)
    with st.spinner(words["loading"]):
        flight_missions.judge_pending(LEVEL, mission, payload["id"], flight_missions.flown(table, engines))
    flight_missions.render_debrief(LEVEL, payload["id"])
    flight_engines.render_specs(engine.design, table, LEVEL, words)

with st.expander(words["limits.title"]):
    st.markdown(content.render(words["limits"], LEVEL), unsafe_allow_html=True)
    if LEVEL == levels.ENGINEER:
        st.markdown(flight.citations())
