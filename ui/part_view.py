"""The part pages (SPEC 15.3): one page per part of the engine, at the depth of each level.

Every page has the part's name, a compact live engine map at the top (the part is
highlighted; clicking another part opens its page), Previous/Next buttons along the
air's path, and buttons for every part (keyboard and screen readers). Below that:

 - Explorer: the guide's introduction and "Read to me", what the part does, an
   everyday analogy, a hands-on demo computed with the model (ui/part_demos.py),
   "What if it were missing?", and one quiz question.
 - Pilot: real names and units, the live before-and-after chart in the map, the
   numbers at the current throttle, what the part is made of, what can go wrong,
   and one "Why?" explainer.
 - Engineer: the governing equations (ui/equations.py), the steady operating point,
   a what-if slider for this component's efficiency alone with its effect on thrust
   and TSFC, the part's process highlighted on the T-s diagram, and its operating
   limits from thermo/checks.py.

All text comes from content/<level>/parts/<part>.md and content/<level>/part_page.md.
"""

import html
from dataclasses import asdict

import streamlit as st

from thermo import EngineInputs
from thermo.constants import F_STOICHIOMETRIC, T3_LIMIT, T_BLADE_CAUTION_MARGIN
from realworld import data as realworld
from ui import (combustor_lab, content, engine_diagram, engine_view, equations, guide, layout, part_demos, parts, plots,
                shell, tc_component, theme, units, variables)

PERCENT = 100.0
N_PER_KN = 1000.0
KMH_PER_MPS = 3.6  # km/h per m/s
SECONDS_PER_MINUTE = 60.0
RAM_EXAMPLE = {"V0": 250.0, "altitude": 11000.0}  # m/s and m, the flight condition the Pilot inlet "Why?" quotes
QUIZ_KEY = "tc_quiz"  # session state: {part: True when answered right}
BADGES_KEY = "tc_badges"  # session state: set of earned badge keys
QUIZ_BADGE = "engine_expert"
CHOICES = ("a", "b", "c")
DEMO_LEVER_DEFAULT = 50  # %, starting position of the demos' power levers
BAR_HEIGHT = 18  # px, the demos' bars

EXPLORER_CSS = """<style>
div[class*="st-key-kb_page_"] p, div[class*="st-key-kb_page_"] li { font-size: 1.12rem; line-height: 1.6; }
div[class*="st-key-kb_page_"] .stButton button { min-height: 2.9rem; padding: 0.3rem 1.2rem; }
.tc-big { font-size: 1.3rem; font-weight: 600; line-height: 1.4; }
.tc-bar { position: relative; height: %(bar)dpx; border-radius: 9px; background: %(grid)s; overflow: hidden; margin: 4px 0 10px; }
.tc-bar span { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 9px; transition: width 0.4s ease; }
.tc-spin { display: inline-block; animation: tc-spin linear infinite; }
@keyframes tc-spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .tc-spin { animation: none; } }
</style>"""


# --- Small pieces ---------------------------------------------------------------------------------


def _design_key(design):
    """Return EngineInputs as a hashable tuple (a cache key)."""
    return tuple(sorted(asdict(design).items()))


def _bar(fraction, color):
    """Return an HTML bar filled to `fraction` (0-1)."""
    width = max(0.0, min(fraction, 1.0)) * PERCENT
    return f'<div class="tc-bar"><span style="width:{width:.1f}%; background:{color};"></span></div>'


def _big(label, value):
    """Draw a label and a big value."""
    st.markdown(f"**{html.escape(label)}**")
    st.markdown(f'<div class="tc-big">{value}</div>', unsafe_allow_html=True)


def _temperature(T, level):
    return html.escape(units.format_temperature(T, level))


def quiz_order(part_key):
    """Return the order the quiz choices are shown in (a fixed rotation per part, so the right one moves)."""
    shift = parts.PART_KEYS.index(part_key) % len(CHOICES)
    return CHOICES[shift:] + CHOICES[:shift]


def quiz_progress():
    """Return {part: answered right} for the Explorer part quizzes."""
    return dict(st.session_state.get(QUIZ_KEY, {}))


def _record_quiz(part_key, right):
    progress = quiz_progress()
    progress[part_key] = progress.get(part_key, False) or right
    st.session_state[QUIZ_KEY] = progress
    if all(progress.get(key) for key in parts.PART_KEYS):
        st.session_state[BADGES_KEY] = set(st.session_state.get(BADGES_KEY, set())) | {QUIZ_BADGE}


def page_values(part_key, design, throttle, level):
    """Return the numbers a part's text quotes ({placeholders}), computed from the model and realworld/data.py."""
    values = engine_view.part_values(design)
    result = part_demos.engine_at(design, throttle)
    melt_low, _ = units.reference_range_K("superalloy_melting")
    values.update({
        "limit": units.format_temperature(design.T_blade_limit, level),
        "T4": units.format_temperature(result.stations["4"].T, level),
        "melt": units.format_temperature(melt_low, level),
        "co2": f"{realworld.value('co2_per_kg_fuel'):.2f}",
        "height": f"{design.LHV * N_PER_KN / units.weight_N('car_mass'):,.0f}",  # 1 kg of fuel's energy lifts a car
        "power": f"{result.performance.compressor_power:,.0f}",
        "T3_limit": f"{T3_LIMIT:.0f}",
        "f_stoich": f"{F_STOICHIOMETRIC}",
        "caution": f"{T_BLADE_CAUTION_MARGIN:.0f}",
        "T_blade": f"{design.T_blade_limit:.0f}",
        # What it takes to build (SPEC 14.7.2), from realworld/data.py
        "nozzle_parts": f"{realworld.value('leap_nozzle_parts'):.0f}",
        "nozzle_lighter": f"{100 * realworld.value('leap_nozzle_weight_saving'):.0f}",
        "nozzle_durable": f"{realworld.value('leap_nozzle_durability'):.0f}",
        "blade_cost": f"{100 * realworld.value('gas_turbine_blade_cost_share'):.0f}",
    })
    if part_key == "compressor":
        thrust = part_demos.what_if(design, PERCENT, "r_p", 1.0)["thrust"]
        values["push"] = "zero" if thrust < 1e-3 else f"{thrust:.1f} kN"
    if part_key == "inlet":
        cruise = part_demos.engine_at(EngineInputs(**{**asdict(design), **RAM_EXAMPLE}), PERCENT)
        values.update({"speed": f"{RAM_EXAMPLE['V0']:.0f}", "altitude": f"{RAM_EXAMPLE['altitude']:,.0f}",
                       "ram": f"{cruise.stations['2'].P / cruise.stations['0'].P:.2f}"})
    if level == "engineer" and plots.finite_result(result):  # every equation variable, for "What this means"
        values = {**variables.placeholders(variables.context(result)), **values}
    return values


# --- Header, map and navigation ---------------------------------------------------------------------


def _render_navigation(part_key, level, words):
    """Previous/Next along the air's path (or Back for a side part), and a button for every part."""
    def name(key):
        return parts.names(key, level)[0]

    previous, following, back = parts.previous_part(part_key), parts.next_part(part_key), parts.back_part(part_key)
    left, right = st.columns(2)
    if back:
        back_name = name(back)
        back_name = back_name[:1].lower() + back_name[1:] if level == "explorer" else back_name.lower()
        left.button(content.fill(words["back"], {"name": back_name}),
                    key="part_back", on_click=parts.show, args=(back,), **theme.stretch_button())
    elif previous:
        left.button(content.fill(words["previous"], {"name": name(previous)}), key="part_previous",
                    on_click=parts.show, args=(previous,), **theme.stretch_button())
    if following:
        right.button(content.fill(words["next"], {"name": name(following)}), key="part_next", on_click=parts.show,
                     args=(following,), **theme.stretch_button())
    engine_view.render_part_buttons(level, "part_jump", part_key, parts.show, words["parts_label"])


def render_map(part_key, level, bench, design, throttle, running, tau, fuel_price=None):
    """Draw the compact live engine map with this part highlighted (clicking another part opens it)."""
    words = content.sections("part_page", level)
    name, _ = parts.names(part_key, level)
    panels = []
    if level != "explorer":
        title = engine_diagram.PANEL_TITLES["part"].replace("this part", engine_diagram.explore_name(part_key, level))
        panels = [{"id": "part", "title": title}]
    interactive = engine_diagram.interaction(level, mode="map", focus=part_key, values=engine_view.part_values(design))
    engine_view.render_engine_component(bench, design, throttle, running, level=level, panels=panels, tau=tau,
                                        fuel_price=fuel_price, key="engine_part", interactive=interactive,
                                        gauges=False)
    st.caption(words["map_caption"])


# --- Explorer -----------------------------------------------------------------------------------------


def _demo_inlet(design, words):
    altitude = st.select_slider(words["demo.altitude"], part_demos.INLET_ALTITUDES, value=0, key="demo_inlet",
                                format_func=lambda value: f"{value:,}")
    demo = part_demos.inlet_demo(design, altitude)
    left, right = st.columns(2)
    with left:
        _big(words["demo.outside"], _temperature(demo["T0"], "explorer"))
    with right:
        _big(words["demo.air"], html.escape(content.fill(words["demo.kg"], {"value": f"{demo['m_dot']:.0f}"})))
        st.markdown(_bar(demo["fraction"], theme.SERIES[0]), unsafe_allow_html=True)
        st.caption(content.fill(words["demo.share"], {"value": f"{PERCENT * demo['fraction']:.0f}"}))


def _demo_compressor(design, words):
    key = "demo_pump"
    presses = st.session_state.get(key, 0)
    left, right = st.columns(2)
    if left.button(words["demo.pump"], key="demo_pump_button", type="primary", **theme.stretch_button(),
                   disabled=presses >= part_demos.PUMP_STROKES):
        presses = min(presses + 1, part_demos.PUMP_STROKES)
    if right.button(words["demo.reset"], key="demo_pump_reset", **theme.stretch_button()):
        presses = 0
    st.session_state[key] = presses
    demo = part_demos.compressor_demo(design, presses)
    full = part_demos.compressor_demo(design, part_demos.PUMP_STROKES)
    squeeze, heat = st.columns(2)
    with squeeze:
        _big(words["demo.squeeze"], html.escape(content.fill(words["demo.times"], {"value": f"{demo['r_p']:.1f}"})))
        st.markdown(_bar(demo["r_p"] / full["r_p"], theme.SERIES[0]), unsafe_allow_html=True)
    with heat:
        _big(words["demo.temperature"], _temperature(demo["T_out"], "explorer"))
        fraction = (demo["T_out"] - demo["T_in"]) / max(full["T_out"] - full["T_in"], 1.0)
        st.markdown(_bar(fraction, theme.temperature_color(demo["T_out"])), unsafe_allow_html=True)


def _flame_svg(size):
    """Return a flame drawing whose size and color follow `size` (0-1)."""
    height = 30 + 60 * size
    color = theme.temperature_color(900 + 1200 * size)
    return (f'<svg viewBox="0 0 60 100" width="72" height="110" role="img" aria-label="flame">'
            f'<path d="M30 {100 - height:.0f} C 48 {100 - height * 0.6:.0f}, 52 86, 30 98 C 8 86, 12 '
            f'{100 - height * 0.6:.0f}, 30 {100 - height:.0f} Z" fill="{color}" opacity="0.95"/></svg>')


def _demo_combustor(design, words):
    throttle = st.slider(words["demo.fuel"], 0, 100, DEMO_LEVER_DEFAULT, key="demo_fuel", format="%d %%")
    demo = part_demos.combustor_demo(design, throttle, engine_diagram.glow_reference(design))
    picture, numbers = st.columns([1, 3])
    picture.markdown(_flame_svg(demo["flame"]), unsafe_allow_html=True)
    with numbers:
        heat = units.temperature_phrase(demo["T_out"])
        _big(words["demo.temperature"], _temperature(demo["T_out"], "explorer"))
        if heat:
            st.caption(heat.capitalize())
        st.markdown(html.escape(content.fill(words["demo.flow"],
                                             {"value": f"{units.fuel_buckets_per_minute(demo['m_dot_f']):.1f}"})))


def _spinner(spool_percent, symbol="\u2738"):
    """Return a spinning pinwheel symbol whose speed follows the spool level."""
    seconds = 6.0 / max(spool_percent / PERCENT, 0.05)
    return f'<span class="tc-spin" style="animation-duration:{seconds:.2f}s; font-size:3rem;">{symbol}</span>'


def _demo_turbine(design, words):
    throttle = st.slider(words["demo.lever"], 0, 100, DEMO_LEVER_DEFAULT, key="demo_turbine", format="%d %%")
    demo = part_demos.turbine_demo(design, throttle)
    picture, numbers = st.columns([1, 3])
    picture.markdown(_spinner(demo["spool"]), unsafe_allow_html=True)
    with numbers:
        _big(words["demo.heat"], _temperature(demo["T4"], "explorer"))
        _big(words["demo.power"], f"{demo['turbine_power']:,.0f} kW")
        st.caption(f"{words['demo.spin']}: {demo['spool']:.0f} %")


def _demo_nozzle(design, words):
    profile = part_demos.nozzle_profile(design)
    if not profile["speed"]:
        st.info(words["demo.note"])
        return
    count = len(profile["speed"])
    index = st.slider(words["demo.where"], 1, count, 1, key="demo_nozzle") - 1
    opening, speed = st.columns(2)
    with opening:
        _big(words["demo.opening"], f"{PERCENT * profile['area'][index]:.0f} %")
        st.markdown(_bar(profile["area"][index], theme.SERIES[0]), unsafe_allow_html=True)
    with speed:
        mps = profile["speed"][index]
        _big(words["demo.speed"], f"{mps:,.0f} m/s")
        st.markdown(_bar(mps / max(profile["speed"]), theme.SERIES[1]), unsafe_allow_html=True)
        st.caption(content.fill(words["demo.kmh"], {"value": f"{mps * KMH_PER_MPS:,.0f}"}))
    return profile["throat"]


def _demo_shaft(design, words):
    throttle = st.slider(words["demo.lever"], 0, 100, DEMO_LEVER_DEFAULT, key="demo_shaft", format="%d %%")
    demo = part_demos.shaft_demo(design, throttle)
    picture, makes, uses = st.columns([1, 2, 2])
    picture.markdown(_spinner(demo["spool"], "\u2699"), unsafe_allow_html=True)
    with makes:
        _big(words["demo.turbine"], f"{demo['turbine_power']:,.0f} kW")
    with uses:
        _big(words["demo.compressor"], f"{demo['compressor_power']:,.0f} kW")
    st.caption(f"{words['demo.spin']}: {demo['spool']:.0f} %")


def _demo_fuel_line(design, words):
    throttle = st.slider(words["demo.lever"], 0, 100, DEMO_LEVER_DEFAULT, key="demo_fuel_line", format="%d %%")
    demo = part_demos.fuel_demo(design, throttle)
    comparisons = content.sections("comparisons", "explorer")
    _big(words["demo.flow"], html.escape(content.fill(comparisons["fuel"],
                                                      {"count": f"{units.fuel_buckets_per_minute(demo['m_dot_f']):.1f}"})))
    for label, share, color in ((words["demo.jet"], demo["jet"], theme.SERIES[2]),
                                (words["demo.heat"], demo["heat"], theme.SERIES[1]),
                                (words["demo.other"], demo["other"], theme.INK_MUTED)):
        st.markdown(f"{html.escape(label)}: **{PERCENT * share:.0f} %**")
        st.markdown(_bar(share, color), unsafe_allow_html=True)
    co2, cost = st.columns(2)
    with co2:
        _big(words["demo.co2"], f"{units.co2_kg_per_hour(demo['m_dot_f']) / SECONDS_PER_MINUTE:,.0f} kg")
    with cost:
        _big(words["demo.cost"], f"US$ {units.fuel_cost_per_hour(demo['m_dot_f'], units.default_fuel_price()):,.0f}")


DEMOS = {"inlet": _demo_inlet, "compressor": _demo_compressor, "combustor": _demo_combustor,
         "turbine": _demo_turbine, "nozzle": _demo_nozzle, "shaft": _demo_shaft, "fuel_line": _demo_fuel_line}
EXTRA_SECTIONS = {"nozzle": ("push_back",), "turbine": ("too_hot",), "fuel_line": ("energy", "changes", "cost")}


def _render_quiz(part_key, text, words):
    order = quiz_order(part_key)
    labels = {choice: text[f"quiz.{choice}"] for choice in CHOICES}
    widget = f"quiz_{part_key}"
    st.subheader(words["quiz_title"])
    choice = st.radio(text["quiz.question"], order, index=None, key=widget, format_func=labels.get)
    if st.button(words["quiz_check"], key=f"{widget}_check", disabled=choice is None):
        right = choice == text["quiz.answer"]
        _record_quiz(part_key, right)
        st.session_state[f"{widget}_result"] = right
    result = st.session_state.get(f"{widget}_result")
    if result is True:
        st.success(text["quiz.right"], icon=":material/star:")
    elif result is False:
        st.info(text["quiz.wrong"], icon=":material/lightbulb:")
    progress = quiz_progress()
    done = sum(1 for key in parts.PART_KEYS if progress.get(key))
    st.caption(content.fill(words["quiz_count"], {"done": done, "total": len(parts.PART_KEYS)}))
    if QUIZ_BADGE in st.session_state.get(BADGES_KEY, set()):
        st.success(words["quiz_badge"], icon=":material/military_tech:")


def _key_idea(text, words, level, values):
    """Draw the part's "Key idea" callout (SPEC 16.4)."""
    st.markdown(f'<div class="tc-key"><b>{html.escape(words["key_idea_title"])}</b>'
                f'{content.render(text["key_idea"], level, values)}</div>', unsafe_allow_html=True)


def render_explorer(part_key, design, throttle):
    """The Explorer part page body (SPEC 15.3)."""
    level = "explorer"
    text = parts.text(part_key, level)
    words = content.sections("part_page", level)
    values = page_values(part_key, design, throttle, level)
    told, tried = st.columns(2, gap="medium")
    with told, layout.reading("what"):
        st.subheader(words["what_title"])
        st.markdown(content.render(text["what"], level, values), unsafe_allow_html=True)
        for key in EXTRA_SECTIONS.get(part_key, ()):
            st.markdown(content.render(text[key], level, values), unsafe_allow_html=True)
        _key_idea(text, words, level, values)
        st.subheader(words["analogy_title"])
        st.markdown(content.render(text["analogy"], level, values), unsafe_allow_html=True)
    with tried, layout.panel("demo"):
        st.subheader(words["demo_title"])
        st.markdown(content.render(text["demo.intro"], level, values), unsafe_allow_html=True)
        throat = DEMOS[part_key](design, text)
        if part_key != "nozzle" or throat:
            st.caption(content.plain(text["demo.note"], values))
    cards = layout.grid("part", wide=True)
    with cards, layout.panel("build"):
        st.subheader(words["build_title"])
        st.markdown(content.render(text["build"], level, values), unsafe_allow_html=True)
        st.subheader(words["missing_title"])
        st.markdown(content.render(text["missing"], level, values), unsafe_allow_html=True)
    with cards, layout.panel("quiz"):
        _render_quiz(part_key, text, words)


def explorer_reading(part_key, design, throttle):
    """Return the plain text "Read to me" reads for a part page."""
    text = parts.text(part_key, "explorer")
    values = page_values(part_key, design, throttle, "explorer")
    keys = ("guide", "what") + EXTRA_SECTIONS.get(part_key, ()) + ("analogy", "missing")
    return " ".join(content.plain(text[key], values) for key in keys)


# --- Pilot ---------------------------------------------------------------------------------------------


def render_pilot(part_key, design, throttle, fuel_price):
    """The Pilot part page body (SPEC 15.3)."""
    level = "pilot"
    text = parts.text(part_key, level)
    words = content.sections("part_page", level)
    values = page_values(part_key, design, throttle, level)
    part = parts.PARTS[part_key]
    told, numbers = st.columns(2, gap="medium")
    with told, layout.reading("what"):
        st.subheader(words["what_title"])
        st.markdown(content.render(text["what"], level, values), unsafe_allow_html=True)
        _key_idea(text, words, level, values)
    with numbers:
        result = part_demos.engine_at(design, throttle)
        if plots.finite_result(result):
            title = words["numbers_title"] if part.station_in else words["numbers_side"]
            st.markdown(f"**{title}** ({throttle:.0f} %)")
            columns = [*st.columns(2), *st.columns(2)]
            if part.station_in:
                a, b = result.stations[part.station_in], result.stations[part.station_out]
                columns[0].metric("Temperature in", f"{units.celsius(a.T):,.0f} {units.DEGREE}C", help=f"{a.T:,.0f} K")
                columns[1].metric("Temperature out", f"{units.celsius(b.T):,.0f} {units.DEGREE}C", help=f"{b.T:,.0f} K")
                columns[2].metric("Pressure in", f"{a.P:,.1f} kPa")
                columns[3].metric("Pressure out", f"{b.P:,.1f} kPa")
            elif part_key == "shaft":
                columns[0].metric("Turbine power", f"{result.performance.turbine_power:,.0f} kW")
                columns[1].metric("Compressor power", f"{result.performance.compressor_power:,.0f} kW")
            else:
                columns[0].metric("Fuel flow", f"{units.fuel_liters_per_hour(result.m_dot_f):,.0f} L/h")
                columns[1].metric("Fuel mass flow", f"{result.m_dot_f:.3f} kg/s")
                columns[2].metric("Fuel cost", f"US$ {units.fuel_cost_per_hour(result.m_dot_f, fuel_price):,.0f}/h")
                columns[3].metric("CO\u2082", f"{units.co2_kg_per_hour(result.m_dot_f):,.0f} kg/h")
    cards = layout.grid("part", wide=True)
    with cards, layout.panel("build"):
        st.subheader(words["build_title"])
        st.markdown(content.render(text["materials"], level, values), unsafe_allow_html=True)
        st.markdown(content.render(text["build"], level, values), unsafe_allow_html=True)
    with cards, layout.panel("wrong"):
        st.subheader(words["wrong_title"])
        st.markdown(content.render(text["wrong"], level, values), unsafe_allow_html=True)
        st.subheader(text["why.title"])
        st.markdown(content.render(text["why"], level, values), unsafe_allow_html=True)


# --- Engineer ------------------------------------------------------------------------------------------


@st.cache_data(max_entries=32, show_spinner=False)
def _what_if_curve(design_values, throttle, field):
    """Thrust and TSFC across one input's range (cached per design, throttle and input)."""
    return part_demos.what_if_curve(EngineInputs(**dict(design_values)), throttle, field)


def _render_steady_numbers(part, result, words):
    st.subheader(words["numbers_title"])
    columns = [*st.columns(2), *st.columns(2)]
    if part.station_in:
        a, b = result.stations[part.station_in], result.stations[part.station_out]
        summary = result.components[part.component]
        columns[0].metric(f"T{part.station_in} [K]", f"{a.T:.1f}")
        columns[1].metric(f"T{part.station_out} [K]", f"{b.T:.1f}")
        columns[2].metric(f"P{part.station_in} [kPa]", f"{a.P:.1f}")
        columns[3].metric(f"P{part.station_out} [kPa]", f"{b.P:.1f}")
        columns = st.columns(3)
        work_name = "Heat added q_in" if part.component == "combustor" else "Work"
        energy = summary.heat if part.component == "combustor" else summary.work
        columns[0].metric(f"{work_name} [kJ/kg air]", f"{energy:,.1f}")
        columns[1].metric("Efficiency", f"{summary.efficiency:.3f}")
        columns[2].metric("s_gen [kJ/(kg K)]", "None" if summary.s_gen is None else f"{summary.s_gen:.5f}")
    elif part.key == "shaft":
        columns[0].metric("W_t [kW]", f"{result.performance.turbine_power:,.0f}")
        columns[1].metric("W_c [kW]", f"{result.performance.compressor_power:,.0f}")
        columns[2].metric("Shaft loss [kW]", f"{plots.energy_flows(result)['shaft_loss']:,.1f}")
        columns[3].metric("eta_m", f"{result.inputs.eta_m:.3f}")
    else:
        columns[0].metric("m_dot_f [kg/s]", f"{result.m_dot_f:.4f}")
        columns[1].metric("f [-]", f"{result.f:.5f}")
        columns[2].metric("Q_in [kW]", f"{result.performance.heat_input_rate:,.0f}")
        tsfc = result.performance.tsfc_g_per_kN_s
        columns[3].metric("TSFC [g/(kN s)]", "n/a" if tsfc is None else f"{tsfc:.2f}")


def _render_what_if(part, design, throttle, words):
    field = part.efficiency or "LHV"
    st.subheader(words["what_if_title"])
    if part.efficiency is None:
        st.caption(words["no_efficiency"])
    st.caption(words["what_if_help"])
    low, high = part_demos.efficiency_range(field)
    current = float(getattr(design, field))
    step = 100.0 if field == "LHV" else 0.01
    chosen = st.slider(field, float(low), float(high), min(max(current, low), high), step=step,
                       key=f"what_if_{part.key}")
    base = part_demos.what_if(design, throttle, field, current)
    new = part_demos.what_if(design, throttle, field, chosen)
    left, right = st.columns(2)
    thrust_change = new["thrust"] - base["thrust"]
    left.metric("Thrust [kN]", f"{new['thrust']:.2f}", f"{thrust_change:+.2f} kN" if abs(thrust_change) >= 0.005 else None)
    if new["tsfc"] is not None and base["tsfc"] is not None:
        tsfc_change = new["tsfc"] - base["tsfc"]
        right.metric("TSFC [g/(kN s)]", f"{new['tsfc']:.2f}", f"{tsfc_change:+.2f}" if abs(tsfc_change) >= 0.005 else None,
                     delta_color="inverse")
    curve = _what_if_curve(_design_key(design), throttle, field)
    theme.show_plotly(plots.what_if_figure(curve, field, current, chosen), key=f"what_if_plot_{part.key}")


def _render_limits(part, result, text, words, values):
    st.subheader(words["limits_title"])
    st.markdown(content.render(text["limits"], "engineer", values), unsafe_allow_html=True)
    relevant = [warning for warning in result.warnings if warning.code in part.limits]
    if not relevant:
        if part.limits:
            st.success("Within this part's limits at the current operating point.", icon=":material/check_circle:")
        return
    for warning in relevant:
        show = st.error if warning.severity == "critical" else st.warning
        show(warning.message, icon=":material/warning:")


BUILD_SOURCES = {  # the sourced numbers each Engineer build section quotes (realworld/data.py)
    "combustor": ("leap_nozzle_parts", "leap_nozzle_weight_saving", "leap_nozzle_durability"),
    "turbine": ("gas_turbine_blade_cost_share",),
}


def _build_sources(part_key):
    """The citations under a build section (or the note that it states general engineering practice)."""
    keys = BUILD_SOURCES.get(part_key, ())
    if not keys:
        return "General engineering practice; no figures quoted."
    return " ".join(realworld.citation(key) for key in keys)


def render_engineer(part_key, design, throttle):
    """The Engineer part page body (SPEC 15.3)."""
    level = "engineer"
    text = parts.text(part_key, level)
    words = content.sections("part_page", level)
    values = page_values(part_key, design, throttle, level)
    part = parts.PARTS[part_key]
    result = part_demos.engine_at(design, throttle)
    finite = plots.finite_result(result)
    ctx = variables.context(result) if finite else None
    told, numbers = st.columns(2, gap="medium")
    with told, layout.reading("what"):
        st.subheader(words["what_does_title"])
        st.markdown(content.render(text["summary"], level, values), unsafe_allow_html=True)
        _key_idea(text, words, level, values)
    with numbers:
        if finite:
            _render_steady_numbers(part, result, words)
            _render_limits(part, result, text, words, values)
        else:
            engine_view.render_warnings(result)
    if part_key == "combustor":
        st.divider()
        combustor_lab.render(design, throttle, design.dp_b_frac)
        st.divider()
    names = ["equations_title"] + (["what_if_title", "ts_title", "build_title"] if finite else [])
    tabs = dict(zip(names, st.tabs([words[name] for name in names])))
    with tabs["equations_title"], layout.reading("equations"):
        heading, location, group = equations.part_section(part_key, part.component)
        st.caption(f"{heading}: {location}. {words['variables_title']}: live values at the current operating point "
                   f"({throttle:.0f} % throttle).")
        for number, (latex, meaning) in enumerate(group):
            shown, table = st.columns([1, 1.15], gap="medium", vertical_alignment="center")
            with shown, st.container(key=f"kb_equation_{number}"):
                st.latex(latex)
                st.caption(meaning)
            if ctx is not None:
                table.markdown(variables.markdown_table(latex, ctx))
        st.markdown(content.render(text["notes"], level, values), unsafe_allow_html=True)
        if finite:
            st.subheader(words["meaning_title"])
            st.markdown(content.render(text["meaning"], level, values), unsafe_allow_html=True)
    if not finite:
        return
    with tabs["what_if_title"]:
        _render_what_if(part, design, throttle, words)
    with tabs["ts_title"]:
        highlight = part.component or {"fuel_line": "combustor"}.get(part_key)
        theme.show_plotly(plots.ts_diagram(result, highlight=highlight), key=f"part_ts_{part_key}")
    with tabs["build_title"], layout.reading("build"):
        st.markdown(content.render(text["build"], level, values), unsafe_allow_html=True)
        st.caption(_build_sources(part_key))


# --- The page ------------------------------------------------------------------------------------------


def render(part_key, level, bench, design, throttle, running, tau, fuel_price=None):
    """Draw a part page.

    Inputs:
        part_key: the part (ui.parts.PART_KEYS).
        level: "explorer", "pilot" or "engineer".
        bench: the Free Play bench (ui.state.FREE_PLAY), whose engine the map shows.
        design: EngineInputs the level runs (ui.levels.level_design).
        throttle: the bench's throttle [%].
        running: whether the bench's engine is running.
        tau: spool time constant [s].
        fuel_price: US$/US gal (Pilot).
    """
    words = content.sections("part_page", level)
    name, real = parts.names(part_key, level)
    if level == "explorer":
        st.markdown(EXPLORER_CSS % {"bar": BAR_HEIGHT, "grid": theme.GRID}, unsafe_allow_html=True)
    st.title(f"{name} \u2014 {real}" if real else name)
    main, side = shell.workspace("part")
    with main:
        render_map(part_key, level, bench, design, throttle, running, tau, fuel_price)
    with side:
        if level == "explorer":
            text = parts.text(part_key, level)
            guide.say(content.render(text["guide"], level, page_values(part_key, design, throttle, level)))
            tc_component.speak_button(explorer_reading(part_key, design, throttle), f"speak_{part_key}",
                                      engine_diagram.theme_colors(),
                                      {"label": words["read_label"], "stop": words["read_stop"],
                                       "unavailable": words["read_unavailable"]})
        _render_navigation(part_key, level, words)
        if not running:
            st.button(words["start"], key="part_start", on_click=bench.start_engine, type="primary")
            st.caption(words["stopped"])
    if level == "explorer":
        render_explorer(part_key, design, throttle)
    elif level == "pilot":
        render_pilot(part_key, design, throttle, fuel_price)
    else:
        render_engineer(part_key, design, throttle)
