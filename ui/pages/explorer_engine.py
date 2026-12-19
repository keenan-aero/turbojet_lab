"""Explorer level: Explore the Engine (SPEC 14.3; the starter page of Phase 7).

The same engine model as every other level, shown with friendly part names, big
buttons, a power lever and everyday comparisons computed from the model's output
and sourced reference values (ui/units.py, realworld/data.py). Only the throttle is
shown; the engine is the app's current one (ui/current_engine.py) and the flight
conditions run at their standard values. The words come
from content/explorer/.
"""

import streamlit as st

from thermo import run_cycle
from realworld import data
from ui import content, controls, current_engine, engine_view, failure_view, layout, levels, plots, shell, state, units
from ui.operating import operating_inputs

LEVEL = levels.EXPLORER
EXPLORER_CSS = """
<style>
div[class*="st-key-kb_page_"] p, div[class*="st-key-kb_page_"] li { font-size: 1.15rem; line-height: 1.6; }
div[class*="st-key-kb_page_"] .stButton button { min-height: 3.2rem; padding: 0.4rem 1.6rem; }
div[class*="st-key-kb_page_"] .stButton button p { font-size: 1.25rem; font-weight: 700; }
.tc-big { font-size: 1.35rem; font-weight: 600; line-height: 1.4; }
</style>
"""

words = content.sections("engine", LEVEL)
st.markdown(EXPLORER_CSS, unsafe_allow_html=True)
st.title(words["title"])
bench = state.FREE_PLAY
design = current_engine.design(LEVEL)
tau = current_engine.tau()
current_engine.render_note(LEVEL, "explorer")
main, side = shell.workspace(first=True)
with side:
    st.markdown(content.render(words["guide"], LEVEL), unsafe_allow_html=True)
    throttle = controls.render_explorer_console(bench, design, tau)
    running = bench.is_running()
    if not running:
        st.info(words["stopped"], icon=":material/power_settings_new:")
    else:
        result = run_cycle(operating_inputs(design, throttle))
        if plots.finite_result(result):
            comparisons = content.sections("comparisons", LEVEL)
            T4 = result.stations["4"].T
            heat = units.temperature_phrase(T4)
            buckets = units.fuel_buckets_per_minute(result.m_dot_f)
            with layout.panel("push"):
                st.markdown(f"**{content.glossary()['thrust']['term'].capitalize()}**")
                st.markdown(f'<div class="tc-big">{units.thrust_phrase(result.performance.thrust)}</div>',
                            unsafe_allow_html=True)
                st.caption(f"{result.performance.thrust / units.N_PER_KN:,.1f} kN")
            with layout.panel("heat"):
                st.markdown(f"**{content.part_name('combustor', LEVEL)}**")
                st.markdown(f'<div class="tc-big">{units.format_temperature(T4, LEVEL)}</div>', unsafe_allow_html=True)
                st.caption(heat.capitalize() if heat else "")
            with layout.panel("fuel"):
                st.markdown(f"**{content.glossary()['fuel']['term'].capitalize()}**")
                st.markdown(f'<div class="tc-big">{content.fill(comparisons["fuel"], {"count": f"{buckets:.1f}"})}</div>',
                            unsafe_allow_html=True)
                st.caption(f"{result.m_dot_f:.3f} kg/s")
            failure_view.render_blade_meter(result, LEVEL)
with main:
    engine_view.render_exploded_toggle(LEVEL)
    engine_view.render_engine_component(bench, design, throttle, running, level=LEVEL, tau=tau, key="engine_explorer")
    engine_view.render_part_picker(LEVEL, "explorer", design)
    engine_view.render_subsystems(LEVEL)
    if running and plots.finite_result(result):
        st.caption(words["numbers"])
        per_hour = {"buckets": f"{units.fuel_buckets_per_minute(result.m_dot_f) * 60.0:,.0f}",
                    "dollars": f"{units.fuel_cost_per_hour(result.m_dot_f, units.default_fuel_price()):,.0f}",
                    "co2": f"{units.co2_kg_per_hour(result.m_dot_f):,.0f}",
                    "cars": f"{units.co2_kg_per_hour(result.m_dot_f) / data.value('car_mass'):.1f}"}
        st.info(content.fill(words["fuel_counter"], per_hour), icon=":material/local_gas_station:")

    st.subheader(words["what_happens.title"])
    st.markdown(content.render(words["what_happens"], LEVEL), unsafe_allow_html=True)
    st.caption(words["colors"])
