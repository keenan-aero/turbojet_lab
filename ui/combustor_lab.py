"""The Combustor Lab section of the Engineer combustor page (SPEC 16.2).

Streamlit layout and controls only; the model is analysis/combustor_lab.py. The lab
keeps its own controls in session state (keys "lab_*") and never changes the Free
Play bench: "Load the Free Play operating point" copies the bench's air and fuel
flows into the lab.
"""

from dataclasses import replace

import streamlit as st

from analysis import combustor_lab as cl
from realworld import combustor_zones as cz
from thermo.gas import gas_properties
from ui import content, engine_view, plots, theme

LEVEL = "engineer"
PERCENT = 100.0
ANCHOR = "combustor-lab"  # HTML id of the section, for links from Free Play
KEYS = ("lab_fuel", "lab_air", "lab_altitude", "lab_primary", "lab_intermediate", "lab_loss")
AIR_LIMITS = (5.0, 200.0)  # kg/s, the cycle's modeled air-flow range (SPEC 4.2)
ALTITUDE_LIMITS = (0.0, 20000.0)  # m, SPEC 4.2
LOSS_LIMITS = (0.0, 10.0)  # %, SPEC 4.2 range of dP/P3
FUEL_STEP = 0.001  # kg/s
ZONES = (("Primary", 0.0, cz.PRIMARY_END), ("Intermediate", cz.PRIMARY_END, cz.INTERMEDIATE_END),
         ("Dilution", cz.INTERMEDIATE_END, 1.0))


def _set_controls(settings):
    """Write LabSettings into the lab's widget keys."""
    st.session_state["lab_fuel"] = round(settings.m_dot_f, 3)
    st.session_state["lab_air"] = round(settings.m_dot_a, 1)
    st.session_state["lab_altitude"] = float(settings.design.altitude)
    st.session_state["lab_primary"] = round(PERCENT * settings.primary)
    st.session_state["lab_intermediate"] = round(PERCENT * settings.intermediate)
    st.session_state["lab_loss"] = round(PERCENT * settings.loss, 1)


def load_free_play(design, throttle):
    """Copy the Free Play operating point (air and fuel flow) into the lab, with typical zone values."""
    _set_controls(cl.from_operating_point(design, throttle))


def settings_from_controls(design):
    """Return LabSettings from the lab's widget values."""
    state = st.session_state
    return cl.LabSettings(
        design=replace(design, altitude=float(state["lab_altitude"])),
        m_dot_a=float(state["lab_air"]),
        m_dot_f=float(state["lab_fuel"]),
        primary=state["lab_primary"] / PERCENT,
        intermediate=state["lab_intermediate"] / PERCENT,
        loss=state["lab_loss"] / PERCENT,
    )


def _go(design, which):
    """Move the fuel flow to the end of the lean or rich sweep (C2 animates the way there)."""
    settings = settings_from_controls(design)
    target = cl.lean_target(settings) if which == "lean" else cl.rich_target(settings)
    st.session_state["lab_fuel"] = round(target.m_dot_f, 3)


def _render_controls(design, throttle, words):
    """Draw the buttons and sliders; returns the LabSettings they describe."""
    row = theme.button_row("lab_actions")
    with row:
        st.button(words["load"], key="lab_load", icon=":material/download:", on_click=load_free_play,
                  args=(design, throttle))
        st.button(words["reset"], key="lab_reset", icon=":material/restart_alt:", on_click=load_free_play,
                  args=(design, throttle))
        st.button(words["lean"], key="lab_go_lean", icon=":material/trending_down:", on_click=_go,
                  args=(design, "lean"))
        st.button(words["rich"], key="lab_go_rich", icon=":material/trending_up:", on_click=_go,
                  args=(design, "rich"))
    left, right = st.columns(2)
    with left:
        st.slider(words["air"], *AIR_LIMITS, step=0.5, key="lab_air")
        st.slider(words["altitude"], *ALTITUDE_LIMITS, step=250.0, key="lab_altitude")
        _, fuel_max = cl.fuel_limits(settings_from_controls(design))
        fuel_max = round(fuel_max, 3)
        if st.session_state["lab_fuel"] > fuel_max:
            st.session_state["lab_fuel"] = fuel_max
        st.slider(words["fuel"], 0.0, fuel_max, step=FUEL_STEP, format="%.3f", key="lab_fuel",
                  help=words["fuel_help"])
    with right:
        typical = lambda pair: {"low": f"{PERCENT * pair[0]:.0f}", "high": f"{PERCENT * pair[1]:.0f}"}  # noqa: E731
        st.slider(words["primary"], *(int(PERCENT * v) for v in cz.PRIMARY_LIMITS), step=1, key="lab_primary",
                  help=content.fill(words["primary_help"], typical(cz.PRIMARY_TYPICAL)))
        top = int(min(PERCENT * cz.INTERMEDIATE_LIMITS[1], PERCENT - st.session_state["lab_primary"]))
        if st.session_state["lab_intermediate"] > top:
            st.session_state["lab_intermediate"] = top
        st.slider(words["intermediate"], int(PERCENT * cz.INTERMEDIATE_LIMITS[0]), top, step=1,
                  key="lab_intermediate", help=content.fill(words["intermediate_help"], typical(cz.INTERMEDIATE_TYPICAL)))
        st.caption(f"{words['dilution']}: {PERCENT - st.session_state['lab_primary'] - st.session_state['lab_intermediate']:.0f} %")
        st.slider(words["loss"], *LOSS_LIMITS, step=0.5, key="lab_loss",
                  help=content.fill(words["loss_help"], typical(cz.LOSS_TYPICAL)))
    return settings_from_controls(design)


def _render_readings(state):
    """The zone and engine numbers (every one from the model or a sourced value)."""
    columns = st.columns(4)
    columns[0].metric("T3 / P3", f"{state.T3:.0f} K", f"{state.P3:.0f} kPa", delta_color="off")
    columns[1].metric("Fuel-air ratio f", f"{state.f:.4f}", f"phi overall {state.phi_overall:.2f}", delta_color="off")
    columns[2].metric("Primary zone phi", f"{state.phi_primary:.2f}",
                      f"after intermediate {state.phi_intermediate:.2f}", delta_color="off")
    columns[3].metric("Hole jet speed", f"{state.jet_speed:.0f} m/s", "sqrt(2 dP / rho3)", delta_color="off")
    if state.flameout:
        return
    columns = st.columns(4)
    columns[0].metric("Primary zone T (equilibrium)", f"{state.T_primary:.0f} K",
                      f"constant-cp formula: {state.T_primary_constant_cp:.0f} K", delta_color="off")
    columns[1].metric("Hottest gas", f"{state.T_peak:.0f} K", f"at {PERCENT * state.x_peak:.0f} % of the liner",
                      delta_color="off")
    columns[2].metric("Exit T4 / P4", f"{state.T4:.0f} K", f"{state.P4:.0f} kPa", delta_color="off")
    columns[3].metric("Combustion efficiency", f"{state.eta_b:.3f}",
                      f"{state.efficiency_factor:.0%} of design", delta_color="off")
    columns = st.columns(4)
    heat = state.heat_by_zone
    columns[0].metric("Heat released: primary", f"{heat[0] / 1000:.1f} MW")
    columns[1].metric("Heat released: intermediate", f"{heat[1] / 1000:.1f} MW")
    columns[2].metric("Thrust", f"{state.thrust / 1000:.1f} kN")
    columns[3].metric("TSFC", f"{state.tsfc:.2f} g/(kN s)" if state.tsfc is not None else "n/a")


def render(design, throttle, bench_loss):
    """Draw the Combustor Lab.

    Inputs:
        design: EngineInputs of the Free Play bench (the lab borrows its flight condition,
            pressure ratio, efficiencies and gas model).
        throttle: the bench's throttle [%] (for "Load the Free Play operating point").
        bench_loss: the bench's combustor pressure loss dP/P3 [-].
    """
    words = content.sections("combustor_lab", LEVEL)
    if any(key not in st.session_state for key in KEYS):
        load_free_play(design, throttle)
    st.markdown(f'<div id="{ANCHOR}"></div>', unsafe_allow_html=True)
    st.subheader(words["title"])
    st.markdown(content.render(words["intro"], LEVEL), unsafe_allow_html=True)
    settings = _render_controls(design, throttle, words)
    st.info(content.fill(words["loss_note"], {"lab_loss": f"{PERCENT * settings.loss:g}",
                                              "bench_loss": f"{PERCENT * bench_loss:g}"}),
            icon=":material/compare_arrows:")
    state = cl.evaluate(settings)
    engine_view.render_warning_list(state.flags)
    st.markdown(f"**{words['metrics_title']}**")
    _render_readings(state)
    if state.flameout:
        st.error(content.fill(words["flameout_note"], {"phi_p": f"{state.phi_primary:.2f}",
                                                       "blowout": f"{cz.LEAN_BLOWOUT:.2f}"}),
                 icon=":material/local_fire_department:")
    st.markdown(f"**{words['profile_title']}**")
    theme.show_plotly(plots.combustor_profile_figure(state, ZONES), key="lab_profile")
    st.caption(words["profile_caption"])
    if not state.flameout:
        cp_hot = gas_properties(design.gas_model)[1].cp
        st.markdown(content.fill(words["delta_note"], {
            "T_eq": f"{state.T_eq_exit:.0f}", "T4": f"{state.T4:.0f}", "delta": f"{state.delta:+.0f}",
            "cp": f"{cp_hot:g}", "direction": "easier" if state.delta > 0 else "harder",
            "fuel_word": "less" if state.delta > 0 else "more"}))
    st.caption(words["approximate"])
