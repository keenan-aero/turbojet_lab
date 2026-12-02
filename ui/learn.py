"""Pilot learn panels (SPEC 14.4): "Why?" explainers and the Brayton-cycle introduction.

Every number in the explanations comes from the model at the current operating point
(or the ISA and sourced values it already uses); the words live in content/pilot/engine.md.
"""

import streamlit as st

from game.missions import steady_point
from thermo.atmosphere import ambient_conditions
from ui import content, units

LEVEL = "pilot"
SEA_LEVEL_DENSITY_ALTITUDE = 0.0  # m


def density_ratio(design):
    """Return the ambient density at the flight altitude over the sea-level density (ISA, same day offset)."""
    T, P = ambient_conditions(design.altitude, design.delta_T_amb)
    T_sl, P_sl = ambient_conditions(SEA_LEVEL_DENSITY_ALTITUDE, design.delta_T_amb)
    return (P / T) / (P_sl / T_sl)  # rho = P/(R T); R cancels


def why_values(result, design, price):
    """The numbers the "Why?" panels quote."""
    perf = result.performance
    return {
        "T4": f"{result.stations['4'].T:,.0f}", "air": f"{result.m_dot_a:,.1f}", "V6": f"{result.stations['6'].V:,.0f}",
        "altitude": f"{design.altitude:,.0f}", "density": f"{density_ratio(design):.2f}",
        "air_design": f"{design.m_dot_a:,.0f}", "eta_th": f"{perf.eta_th:.2f}", "fuel": f"{result.m_dot_f:.3f}",
        "liters": f"{units.fuel_liters_per_hour(result.m_dot_f):,.0f}", "price": f"{price:.2f}",
        "cost": f"{units.fuel_cost_per_hour(result.m_dot_f, price):,.0f}",
    }


def render_why(result, design, price, words):
    """The four "Why?" expanders under the Fly the Engine results."""
    values = why_values(result, design, price)
    for topic in ("thrust", "altitude", "efficiency", "cost"):
        with st.expander(words[f"why.{topic}.title"], icon=":material/help:"):
            st.markdown(content.render(words[f"why.{topic}"], LEVEL, values), unsafe_allow_html=True)


def brayton_values(result):
    """The station numbers the Brayton introduction quotes."""
    s = result.stations
    return {"r_p": f"{result.inputs.r_p:.1f}", "P0": f"{s['0'].P:,.1f}", "P2": f"{s['2'].P:,.1f}",
            "P3": f"{s['3'].P:,.0f}", "T2": f"{s['2'].T:,.0f}", "T3": f"{s['3'].T:,.0f}", "T4": f"{s['4'].T:,.0f}",
            "V6": f"{s['6'].V:,.0f}", "T6": f"{s['6'].T:,.0f}"}


def render_brayton(design, throttle, words):
    """The Brayton cycle as four steps, with this engine's numbers at its steady point."""
    result = steady_point(design, throttle)
    if result.performance.thrust <= 0.0:
        return
    values = brayton_values(result)
    with st.container(border=True):
        st.subheader(words["brayton.title"])
        st.markdown(content.render(words["brayton.intro"], LEVEL, values), unsafe_allow_html=True)
        for column, step in zip(st.columns(4), ("squeeze", "heat", "expand", "release")):
            with column:
                st.markdown(content.render(words[f"brayton.{step}"], LEVEL, values), unsafe_allow_html=True)
