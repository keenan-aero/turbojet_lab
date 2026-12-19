"""Failure Simulator (SPEC 14.7.4, Pilot and Engineer).

The simulator has its own bench (ui.state.SIMULATOR), so it never changes Free
Play. Injecting a failure records the operating point before it, then:
    bird strike and the fuel-control fault change the engine the simulator runs
    (game.failures.faulty_design), so the engine view spools to the new point and
    the live charts and warnings follow;
    flameout and fuel starvation shut the engine down (no heat, no steady point).
"What happened" quotes the model's numbers before and after. "Repair" removes the
failure; after a flameout the engine is relit with START.
"""

import streamlit as st

from game import failures
from game.missions import steady_point
from realworld import blade_life
from thermo import EngineInputs
from ui import content, controls, engine_view, failure_view, levels, plots, shell, state, theme

STATE_KEY = "sim_failure"  # {"failure": key, "before": {...numbers}} or None
PICK_KEY = "sim_pick"


def active_failure():
    """Return the injected failure's key, or None."""
    record = st.session_state.get(STATE_KEY)
    return record["failure"] if record else None


def running_design(level):
    """The EngineInputs the simulator runs: the bench's (at the level's depth) with any failure applied."""
    design = levels.level_design(state.SIMULATOR.design_inputs(), level)
    failure = active_failure()
    if failure in ("bird_strike", "overtemperature"):
        design = failures.faulty_design(failure, design)
    return design


def _numbers(result):
    """The numbers "What happened" quotes for one operating point."""
    st_ = result.stations
    return {"F": result.performance.thrust / 1000.0, "tsfc": result.performance.tsfc_g_per_kN_s,
            "T3": st_["3"].T, "T4": st_["4"].T, "wc": result.w_c, "fuel": result.m_dot_f}


def inject(level):
    """Button callback: record the operating point, then apply the picked failure."""
    bench = state.SIMULATOR
    failure = st.session_state.get(PICK_KEY)
    if failure is None or not bench.is_running() or active_failure() is not None:
        return
    before = steady_point(running_design(level), bench.throttle_percent())
    st.session_state[STATE_KEY] = {"failure": failure, "before": _numbers(before)}
    if failure == "overtemperature":
        bench.set_controls({"throttle": failures.FULL_THROTTLE})
    if failure in failures.STOPS_ENGINE:
        bench.shut_down_engine()


def repair():
    """Button callback: remove the failure (the engine stays as it is; START relights it after a flameout)."""
    st.session_state[STATE_KEY] = None


def _happened(level, words, design, throttle):
    """The explanation of the latest failure, with before and after numbers from the model."""
    record = st.session_state[STATE_KEY]
    failure, before = record["failure"], record["before"]
    values = {"F_before": f"{before['F']:.1f}", "tsfc_before": f"{before['tsfc']:.2f}",
              "T3_before": f"{before['T3']:.0f}", "wc_before": f"{before['wc']:.1f}",
              "fuel_before": f"{before['fuel']:.3f}", "limit": f"{design.T_blade_limit:.0f}",
              "halving": f"{blade_life.HALVING:g}", "eta_c": f"{EngineInputs().eta_c:.2f}",
              "eta_c_hit": f"{failures.BIRD_STRIKE_ETA_C:.2f}"}
    if failure in ("bird_strike", "overtemperature"):
        after = _numbers(steady_point(design, throttle))
        values.update({"F_after": f"{after['F']:.1f}", "tsfc_after": f"{after['tsfc']:.2f}",
                       "T3_after": f"{after['T3']:.0f}", "wc_after": f"{after['wc']:.1f}",
                       "T4_after": f"{after['T4']:.0f}", "over": f"{after['T4'] - design.T_blade_limit:.0f}",
                       "rate": f"{blade_life.life_rate(after['T4'], design.T_blade_limit):,.0f}"})
        columns = st.columns(3)
        columns[0].metric("Thrust", f"{after['F']:.1f} kN", f"{after['F'] - before['F']:+.1f} kN")
        columns[1].metric("TSFC", f"{after['tsfc']:.2f} g/(kN s)", f"{after['tsfc'] - before['tsfc']:+.2f}",
                          delta_color="inverse")
        columns[2].metric("T4" if level == "engineer" else "Turbine inlet", f"{after['T4']:.0f} K",
                          f"{after['T4'] - before['T4']:+.0f} K", delta_color="inverse")
    st.markdown(f"**{words['happened.title']}**")
    st.markdown(content.render(words[f"happened.{failure}"], level, values), unsafe_allow_html=True)


def render(level):
    """Draw the Failure Simulator at the Pilot or Engineer depth."""
    words = content.sections("simulator", level)
    bench = state.SIMULATOR
    st.title(words["title"])
    st.markdown(content.render(words["intro"], level), unsafe_allow_html=True)
    main, side = shell.workspace()
    with side:
        _render_picker(level, words, bench)
        if level == "engineer":
            controls.render_engine_controls(bench)
    with main:
        _render_bench(level, words, bench)


def _render_picker(level, words, bench):
    """Draw the failure picker with its Inject and Repair buttons."""
    failure, running = active_failure(), bench.is_running()
    labels = {key: words[f"failure.{key}"] for key in failures.SIMULATED}
    st.radio(words["pick"], failures.SIMULATED, format_func=labels.get, key=PICK_KEY, disabled=failure is not None)
    with theme.button_row("sim_actions"):
        st.button(words["inject"], key="sim_inject", type="primary", on_click=inject, args=(level,),
                  disabled=failure is not None or not running, icon=":material/bolt:")
        st.button(words["repair"], key="sim_repair", on_click=repair, disabled=failure is None, icon=":material/build:")
    if failure is None and not running:
        st.caption(words["need_running"])
    if failure is not None:
        st.caption(content.fill(words["injected"], {"name": labels[failure]}))
    st.caption(words["stall_note"])


def _render_bench(level, words, bench):
    """Draw the simulator itself: console, engine, and what happened."""
    design = running_design(level)
    tau = levels.level_tau(bench.spool_tau(), level)
    throttle = controls.render_console(bench, design, allow_time_history=False, level=level, tau=tau)
    running = bench.is_running()
    with st.container():  # always there, so the engine below keeps its frame
        if active_failure() is not None:
            _happened(level, words, design, throttle)
    engine_view.render_engine_component(bench, design, throttle, running, level=level, tau=tau, key="engine_sim")
    if running:
        result = steady_point(design, throttle)
        engine_view.render_warnings(result)
        if plots.finite_result(result):
            failure_view.render_blade_meter(result, level)
