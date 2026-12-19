"""Pilot level: Fly the Engine (SPEC 14.4; the starter page of Phase 7).

Real names and real units, with the controls a pilot has: throttle, altitude,
flight speed, hot or cold day, and the compressor pressure ratio. The air flow follows
the ambient density (learn.fly_design), so thrust falls as the engine climbs. The component
efficiencies and gas-model options are fixed at their standard values and shown as
"engine quality" (ui/levels.py). The live charts show temperature and pressure
through the engine, the energy split and the data recorder; the engineer's T-s
diagram is one toggle away. Fuel cost and CO2 come from the model's fuel flow and
sourced values (realworld/data.py), with an adjustable fuel price.
"""

import streamlit as st

from thermo import run_cycle
from ui import (content, controls, current_engine, engine_diagram, engine_view, failure_view, learn, levels, plots, shell, state,
                units)
from ui.operating import operating_inputs

LEVEL = levels.PILOT
PERCENT = 100.0  # % per unit fraction

words = content.sections("engine", LEVEL)
st.title(words["title"])
st.markdown(content.render(words["intro"], LEVEL), unsafe_allow_html=True)

bench = state.FREE_PLAY
main, side = shell.workspace()
with side:
    price = controls.render_pilot_controls(bench)

with main:
    design = learn.fly_design(current_engine.design(LEVEL))  # Pilot engine, air flow scaled with density
    tau = current_engine.tau()
    throttle = controls.render_console(bench, design, allow_time_history=False, level=LEVEL, tau=tau,
                                       density_air_flow=True)
    running = bench.is_running()

    show_ts = st.toggle(words["engineer_view.label"], key="pilot_engineer_view")
    if show_ts:
        st.markdown(content.render(words["engineer_view.help"], LEVEL), unsafe_allow_html=True)
    panels = engine_diagram.panel_list(LEVEL, show=("ts",) if show_ts else ())
    engine_view.render_exploded_toggle(LEVEL)
    engine_view.render_engine_component(bench, design, throttle, running, level=LEVEL, panels=panels, tau=tau,
                                        fuel_price=price, key="engine_pilot")
    engine_view.render_part_picker(LEVEL, "pilot", design)
    engine_view.render_subsystems(LEVEL)

    if not running:
        st.info(words["stopped"], icon=":material/power_settings_new:")
    else:
        result = run_cycle(operating_inputs(design, throttle))
        st.subheader("Warnings")
        engine_view.render_warnings(result)
        if plots.finite_result(result):
            thrust = result.performance.thrust
            key, count = units.thrust_comparison(thrust)
            thing = content.section("comparisons", f"plural.{key}", "explorer")
            columns = st.columns(4)
            columns[0].metric("Thrust", f"{thrust / units.N_PER_KN:,.1f} kN", help=words["metrics.thrust"])
            columns[0].caption(content.fill(words["push_comparison"], {"count": f"{count:.1f}", "thing": thing}))
            columns[1].metric("Fuel", f"{units.fuel_liters_per_hour(result.m_dot_f):,.0f} L/h", help=words["metrics.fuel"])
            columns[1].caption(f"{result.m_dot_f:.3f} kg/s")
            columns[2].metric("Fuel cost", f"US$ {units.fuel_cost_per_hour(result.m_dot_f, price):,.0f}/h",
                              help=words["metrics.cost"])
            columns[3].metric("CO\u2082", f"{units.co2_kg_per_hour(result.m_dot_f):,.0f} kg/h", help=words["metrics.co2"])
            learn.render_air_flow(result, design, words)
            failure_view.render_blade_meter(result, LEVEL)
            why, cycle, travel = st.tabs([words[name] for name in ("tab.why", "tab.cycle", "tab.trip")])
            with why:
                learn.render_why(result, design, price, words)
            with cycle:
                learn.render_brayton(design, throttle, words)
            with travel:
                hours = st.slider(words["trip.label"], 0.5, 12.0, 2.0, step=0.5, key="pilot_trip_hours", help=words["trip.help"])
                trip = st.columns(3)
                trip[0].metric(words["trip.fuel"], f"{result.m_dot_f * 3600.0 * hours:,.0f} kg")
                trip[1].metric(words["trip.cost"], f"US$ {units.fuel_cost_per_hour(result.m_dot_f, price) * hours:,.0f}")
                trip[2].metric(words["trip.co2"], f"{units.co2_kg_per_hour(result.m_dot_f) * hours:,.0f} kg")

    with st.expander(words["quality.title"]):
        st.markdown(content.fill(words["quality"], {
            "eta_c": f"{PERCENT * design.eta_c:.0f}",
            "eta_t": f"{PERCENT * design.eta_t:.0f}",
            "eta_n": f"{PERCENT * design.eta_n:.0f}",
            "eta_d": f"{PERCENT * design.eta_d:.0f}",
            "eta_b": f"{PERCENT * design.eta_b:.0f}",
        }))
