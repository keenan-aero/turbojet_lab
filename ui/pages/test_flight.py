"""Test Flight (SPEC 17): fly an engine on an aircraft in a 3D world. Every level.

The engine performance is run_cycle's, tabulated before takeoff; the aircraft is an
illustrative jet with arcade handling (realworld/aircraft.py). For now the page flies the
standard engine; the engine picker and the full flight display come next (SPEC 17.3, 17.7).
"""

import streamlit as st

from realworld import aircraft, data
from thermo import EngineInputs
from thermo.constants import SPOOL_TAU_DEFAULT
from ui import content, flight, levels
from ui.state import INPUT_DEFAULTS

FUEL_SHARES = {"light": 0.2, "half": 0.5, "full": 1.0}  # of full tanks
LEVEL = levels.current() or levels.ENGINEER

words = flight.words(LEVEL)
st.title(words["title"])
st.markdown(content.render(words["intro"], LEVEL), unsafe_allow_html=True)

design = EngineInputs(**INPUT_DEFAULTS)
left, right = st.columns(2)
engines = left.radio(words["engines.label"], aircraft.ENGINE_CHOICES, horizontal=True, key="flight_engines",
                     format_func=lambda count: words[f"engines.{count}"], help=words["engines.help"])
load = right.radio(words["fuel.label"], list(FUEL_SHARES), index=1, horizontal=True, key="flight_fuel",
                   format_func=lambda name: content.fill(words[f"fuel.{name}"], {
                       "kg": f"{FUEL_SHARES[name] * aircraft.JET.fuel_max:,.0f}"}),
                   help=words["fuel.help"])
with st.spinner(words["loading"]):
    flight.show(design, SPOOL_TAU_DEFAULT, engines, FUEL_SHARES[load] * aircraft.JET.fuel_max, LEVEL)

with st.expander(words["limits.title"]):
    st.markdown(content.render(words["limits"], LEVEL), unsafe_allow_html=True)
    if LEVEL == levels.ENGINEER:
        st.markdown("\n".join(f"- {data.citation(key)}" for key in aircraft.SOURCES))
