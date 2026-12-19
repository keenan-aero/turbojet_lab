"""Theory & Assumptions page (SPEC 8.7): every governing equation, the assumptions, and the spool-up note.

The equations are written to match the code exactly; each group names the file and
function that implement it.
"""

import streamlit as st

from ui import layout
from ui.equations import ASSUMPTIONS, CLARIFICATIONS, SECTIONS

st.title("Theory & Assumptions")
st.caption(
    "Every equation the simulator solves, grouped by component in flow order, with the file and function that "
    "implement it. Stations: 0 ambient freestream, 2 compressor inlet (diffuser exit), 3 compressor exit, 4 turbine "
    "inlet, 5 turbine exit (nozzle inlet), 6 nozzle exit. Units: T [K], P [kPa], specific energy [kJ/kg], V [m/s], "
    "mass flow [kg/s], thrust [N], power [kW]."
)

with st.container(key="kb_tabs_theory"):
    tabs = st.tabs(["Assumptions", *(heading.split(" (")[0] for heading, _, _ in SECTIONS)])

with tabs[0], layout.reading("assumptions"):
    st.header("Modeling assumptions")
    st.markdown("\n".join(f"{number}. {text}" for number, text in enumerate(ASSUMPTIONS, start=1)))
    st.markdown("**Clarifications of the specification used in the code**")
    st.markdown("\n".join(f"- {text}" for text in CLARIFICATIONS))

for number, (tab, (heading, location, equations)) in enumerate(zip(tabs[1:], SECTIONS)):
    with tab:
        st.header(heading)
        st.caption(location)
        cards = layout.grid(f"theory_{number}", wide=True)
        for line, (latex, meaning) in enumerate(equations):
            with cards, layout.panel(f"equation_{number}_{line}"):
                st.latex(latex)
                st.markdown(meaning)

with tabs[-1]:  # the spool-up section
    st.header("Quasi-steady spool-up: what it does and does not model")
    st.info(
        "**QUASI-STEADY**: the cycle itself is always steady (SSSF). During a spool-up only T4 and the air flow change "
        "with time, and at each instant the engine is treated as a steady cycle at those values. The time constant tau "
        "stands in for rotor inertia; the model does not simulate rotor dynamics or unsteady gas dynamics. Missions "
        "score only the steady point reached after the spool-up has settled.",
        icon=":material/info:",
    )
