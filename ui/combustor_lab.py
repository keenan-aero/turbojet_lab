"""The Combustor Lab section of the Engineer combustor page (SPEC 16.2).

Streamlit layout and controls only; the model is analysis/combustor_lab.py. The lab
keeps its own controls in session state (keys "lab_*") and never changes the Free
Play bench: "Load the Free Play operating point" copies the bench's air and fuel
flows into the lab.
"""

import functools
from dataclasses import replace

import streamlit as st

from analysis import combustor_lab as cl
from realworld import combustor_zones as cz
from thermo import EngineInputs
from thermo.gas import gas_properties
from ui import content, engine_diagram, engine_view, layout, shell, tc_component, theme
from ui.state import INPUT_DEFAULTS

LEVEL = "engineer"
PERCENT = 100.0
ANCHOR = "combustor-lab"  # HTML id of the section, for links from Free Play
KEYS = ("lab_fuel", "lab_air", "lab_altitude", "lab_primary", "lab_intermediate", "lab_loss")
AIR_LIMITS = (5.0, 200.0)  # kg/s, the cycle's modeled air-flow range (SPEC 4.2)
ALTITUDE_LIMITS = (0.0, 20000.0)  # m, SPEC 4.2
LOSS_LIMITS = (0.0, 10.0)  # %, SPEC 4.2 range of dP/P3
FUEL_STEP = 0.001  # kg/s
ANIM_KEY = "lab_anim"  # session state: the animation being shown (from, to, seconds, round)
COMPONENT_KEY = "combustor_view"
TRANSITION_SECONDS = 0.8  # s, a control change plays its model keyframes over this time
SWEEP_SECONDS = 6.0  # s, "Go lean" and "Go rich" play their sweep over this time
CHART_T = (200, 2800)  # K, fixed temperature axis of the drawing's chart
FRAME_CACHE = 48  # cached keyframe lists (they are pure functions of the settings)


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
    """Sweep the fuel flow to past blowout ("lean") or past the blade limit ("rich"), animated."""
    settings = settings_from_controls(design)
    target = cl.lean_target(settings) if which == "lean" else cl.rich_target(settings)
    target = replace(target, m_dot_f=round(target.m_dot_f, 3))  # exactly what the fuel slider will hold
    st.session_state["lab_fuel"] = target.m_dot_f
    previous = st.session_state.get(ANIM_KEY)
    st.session_state[ANIM_KEY] = {"from": settings, "to": target, "seconds": SWEEP_SECONDS,
                                  "frames": cl.SWEEP_FRAMES, "round": (previous or {}).get("round", 0) + 1}


def _animation(settings):
    """Return the animation to show: unchanged if the controls are where it ended, else a new transition."""
    anim = st.session_state.get(ANIM_KEY)
    if anim is None:
        anim = {"from": settings, "to": settings, "seconds": 0.0, "frames": 1, "round": 1}
    elif anim["to"] != settings:
        anim = {"from": anim["to"], "to": settings, "seconds": TRANSITION_SECONDS, "frames": cl.TRANSITION_FRAMES,
                "round": anim["round"] + 1}
    st.session_state[ANIM_KEY] = anim
    return anim


@functools.lru_cache(maxsize=FRAME_CACHE)
def _frames(start, end, count):
    """Model states from start to end (cached: they depend only on the settings)."""
    return tuple(cl.transition(start, end, count)) if count > 1 else (cl.evaluate(end),)


@functools.lru_cache(maxsize=1)
def _references():
    """The default engine at full throttle: the particle-speed and spray-density references of the drawing."""
    state = cl.evaluate(cl.from_operating_point(EngineInputs(**INPUT_DEFAULTS), 100.0))
    return {"q_ref": state.settings.m_dot_a / state.rho3, "jet_ref": state.jet_speed, "fuel_ref": state.settings.m_dot_f}


def _rounded(value, digits):
    """Round a number for the payload; None stays None (a flameout has no T4 or thrust)."""
    return None if value is None else round(float(value), digits)


def frame_payload(state, words):
    """One model state as the drawing needs it (every number from analysis/combustor_lab.py)."""
    s = state.settings
    thrust = None if state.thrust is None else state.thrust / 1000.0  # kN
    return {
        "T3": round(state.T3, 2), "P3": round(state.P3, 2), "P4": round(state.P4, 2), "rho3": round(state.rho3, 4),
        "air": round(s.m_dot_a, 3), "fuel": round(s.m_dot_f, 4), "split": [s.primary, s.intermediate, s.dilution],
        "loss": s.loss, "f": round(state.f, 6), "phi_o": round(state.phi_overall, 4),
        "phi_p": round(state.phi_primary, 4), "phi_i": round(state.phi_intermediate, 4),
        "eff": round(state.efficiency_factor, 4), "eta_b": round(state.eta_b, 4), "flameout": state.flameout,
        "smoke": state.phi_intermediate >= 1.0 and not state.flameout,
        "T4": _rounded(state.T4, 2), "Tp": round(state.T_primary, 1), "Ti": round(state.T_intermediate, 1),
        "Tpk": round(state.T_peak, 1), "xpk": round(state.x_peak, 4), "jet": round(state.jet_speed, 2),
        "flame_end": round(state.flame_end, 4), "thrust": _rounded(thrust, 3),
        "T": [round(T, 1) for T in state.T_profile],
        "flags": [{"severity": flag.severity, "code": flag.code,
                   "short": words.get(f"short.{flag.code}", words["short.other"])} for flag in state.flags],
    }


def payload(frames, seconds, round_number, words):
    """The combustor component's payload: geometry, words and the model keyframes to play."""
    drawing = {key.split(".", 1)[1]: text for key, text in words.items() if key.startswith("drawing.")}
    return {
        "colors": engine_diagram.theme_colors(),
        "heat_scale": [[T, color] for T, color in theme.TEMPERATURE_STOPS],
        "legend_range": [int(theme.TEMPERATURE_STOPS[0][0]), int(theme.TEMPERATURE_STOPS[-1][0])],
        "chart_T": list(CHART_T),
        "words": drawing,
        "geometry": {
            "primary_end": cz.PRIMARY_END, "intermediate_span": list(cz.INTERMEDIATE_SPAN),
            "intermediate_end": cz.INTERMEDIATE_END, "dilution_span": list(cz.DILUTION_SPAN),
            "rows": {name: list(rows) for name, rows in cz.HOLE_ROWS.items()},
            "lean_unstable": cz.LEAN_UNSTABLE, "lean_blowout": cz.LEAN_BLOWOUT, **_references(),
        },
        "x": [round(x, 4) for x in frames[0].x],
        "frames": [frame_payload(state, words) for state in frames],
        "duration": seconds,
        "round": round_number,
    }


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
    st.slider(words["air"], *AIR_LIMITS, step=0.5, key="lab_air")
    st.slider(words["altitude"], *ALTITUDE_LIMITS, step=250.0, key="lab_altitude")
    _, fuel_max = cl.fuel_limits(settings_from_controls(design))
    fuel_max = round(fuel_max, 3)
    if st.session_state["lab_fuel"] > fuel_max:
        st.session_state["lab_fuel"] = fuel_max
    st.slider(words["fuel"], 0.0, fuel_max, step=FUEL_STEP, format="%.3f", key="lab_fuel",
              help=words["fuel_help"])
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
    columns[2].metric("Thrust", f"{state.thrust / 1000:.1f} kN" if state.thrust is not None else "none")
    columns[3].metric("TSFC", f"{state.tsfc:.2f} g/(kN s)" if state.tsfc is not None else "n/a")


def explanation_values(state, words):
    """Placeholder values for the explanations: every number from the model or the sourced split."""
    s = state.settings
    hot = (lambda value: f"{value:.0f}") if not state.flameout else (lambda value: words["no_flame"])
    return {
        "p": f"{PERCENT * s.primary:.0f}", "i": f"{PERCENT * s.intermediate:.0f}", "d": f"{PERCENT * s.dilution:.0f}",
        "phi_p": f"{state.phi_primary:.2f}", "Tp": hot(state.T_primary), "Ti": hot(state.T_intermediate),
        "Tpk": hot(state.T_peak), "T4": hot(state.T4) if state.T4 is not None else words["no_flame"],
        "blade": f"{s.design.T_blade_limit:.0f}",
    }


def _render_explanations(state, words):
    """The zone-by-zone explanations, the parts and the misconceptions box (SPEC 16.2.6)."""
    values = explanation_values(state, words)
    st.subheader(words["explain.title"])
    cards = layout.grid("zones")
    for zone in ("primary", "intermediate", "dilution"):
        with cards, layout.panel(f"zone_{zone}"):
            st.markdown(f"**{words[f'zone.{zone}.title']}**")
            st.markdown(content.render(words[f"zone.{zone}"], LEVEL, values), unsafe_allow_html=True)
    topics = ("swirler", "prediffuser", "injector", "pattern", "turbine")
    for topic, tab in zip(topics, st.tabs([words[f"{topic}.title"] for topic in topics])):
        with tab, layout.reading(f"lab_{topic}"):
            st.markdown(content.render(words[topic], LEVEL, values), unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(f"**{words['misconceptions.title']}**")
        st.markdown(content.render(words["misconceptions"], LEVEL, values), unsafe_allow_html=True)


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
    main, side = shell.workspace("lab")
    with side:
        settings = _render_controls(design, throttle, words)
        st.caption(content.fill(words["loss_note"], {"lab_loss": f"{PERCENT * settings.loss:g}",
                                                  "bench_loss": f"{PERCENT * bench_loss:g}"}))
    with main:
        anim = _animation(settings)
        frames = _frames(anim["from"], anim["to"], anim["frames"])
        state = frames[-1]
        tc_component.show("combustor", payload(frames, anim["seconds"], anim["round"], words), key=COMPONENT_KEY)
        st.caption(words["profile_caption"])
        engine_view.render_warning_list(state.flags)
        st.markdown(f"**{words['metrics_title']}**")
        _render_readings(state)
        if state.flameout:
            st.error(content.fill(words["flameout_note"], {"phi_p": f"{state.phi_primary:.2f}",
                                                           "blowout": f"{cz.LEAN_BLOWOUT:.2f}"}),
                     icon=":material/local_fire_department:")
        if not state.flameout:
            cp_hot = gas_properties(design.gas_model)[1].cp
            st.markdown(content.fill(words["delta_note"], {
                "T_eq": f"{state.T_eq_exit:.0f}", "T4": f"{state.T4:.0f}", "delta": f"{state.delta:+.0f}",
                "cp": f"{cp_hot:g}", "direction": "easier" if state.delta > 0 else "harder",
                "fuel_word": "less" if state.delta > 0 else "more"}))
    _render_explanations(state, words)
    st.caption(words["approximate"])
