"""Shared engine view for Free Play and Missions (SPEC 8.2).

The animated cross-section with its gauges (ui/engine_diagram.py) plays the spool-up
toward the throttle setting in the browser. Everything below it (warnings,
performance, T-s and P-v diagrams, energy-flow Sankey, and the station, component
and conservation tables) shows the steady operating point at the current throttle,
which is where the playback ends.
"""

import time
from dataclasses import asdict

import streamlit as st

from thermo import EngineInputs, run_cycle
from thermo.checks import SEVERITY_CAUTION, SEVERITY_CRITICAL
from thermo.constants import SCRIPTED_DURATION, SCRIPTED_THROTTLE_SCHEDULE
from thermo.dynamics import simulate_rk45
from ui import engine_diagram, plots, spool, theme
from ui.operating import operating_inputs

SEVERITY_ORDER = {SEVERITY_CRITICAL: 0, SEVERITY_CAUTION: 1}
MACHINE_PRECISION = 1e-12  # -, relative residual counted as exact conservation
METRICS_PER_ROW = 4
PLAYBACK_CACHE_ENTRIES = 32


@st.cache_data(max_entries=PLAYBACK_CACHE_ENTRIES, show_spinner=False)
def _playback_samples(design_values, schedule, T4_initial, T4_max, tau):
    """Compute (once per command change) the samples the browser plays back.

    Inputs:
        design_values: tuple of EngineInputs (field, value) pairs.
        schedule, T4_initial, T4_max, tau: the transient's command (see ui.spool.Transient).
    Output:
        engine_diagram.cycle_samples() dict.
    """
    design = EngineInputs(**dict(design_values))
    transient = spool.new_transient(schedule, T4_initial, T4_max, tau, now=0.0)
    return engine_diagram.playback_samples(design, transient)


@st.cache_data(max_entries=PLAYBACK_CACHE_ENTRIES, show_spinner=False)
def _steady_samples(design_values, throttle_fraction):
    """Return the single steady sample shown once a spool-up has settled."""
    return engine_diagram.steady_samples(EngineInputs(**dict(design_values)), throttle_fraction)


def _render_engine_component(bench, design, throttle, running, now):
    """Draw the animated engine and its gauges, starting a new spool-up if the command changed."""
    transient = bench.current_transient(design, throttle, bench.spool_tau(), now)
    design_values = tuple(sorted(asdict(design).items()))
    if transient is None:
        payload = engine_diagram.build_payload(design, running=False, now=now)
    elif spool.is_settled(transient, now):
        samples = _steady_samples(design_values, transient.final_throttle)
        payload = engine_diagram.build_payload(design, True, samples, None, now)
    else:
        samples = _playback_samples(
            design_values, transient.schedule, transient.T4_initial, transient.T4_max, transient.tau
        )
        payload = engine_diagram.build_payload(design, True, samples, transient, now)
    engine_diagram.render(payload)


def render_warnings(result):
    """Draw the warning panel: one severity-labeled, icon-marked row per warning (SPEC 7).

    Input:
        result: CycleResult.
    """
    warnings = sorted(result.warnings, key=lambda warning: SEVERITY_ORDER.get(warning.severity, 2))
    if not warnings:
        st.success("**ALL CLEAR**: every reading is within its operating limits.", icon=":material/check_circle:")
        return
    for warning in warnings:
        where = f" (station {warning.station})" if warning.station else ""
        invalid = " Physically invalid operating point." if warning.physically_invalid else ""
        text = f"{warning.message.rstrip('.')}{where}.{invalid}"
        if warning.severity == SEVERITY_CRITICAL:
            st.error(f"**CRITICAL**: {text}", icon=":material/error:")
        elif warning.severity == SEVERITY_CAUTION:
            st.warning(f"**CAUTION**: {text}", icon=":material/warning:")
        else:
            st.info(f"**INFO**: {text}", icon=":material/info:")


def _render_metrics(result):
    """Draw the headline performance numbers."""
    rows = plots.performance_summary(result)
    for start in range(0, len(rows), METRICS_PER_ROW):
        for column, (label, value, help_text) in zip(st.columns(METRICS_PER_ROW), rows[start : start + METRICS_PER_ROW]):
            column.metric(label, value, help=help_text)


def _render_station_tables(result):
    """Draw the station table and the ideal (isentropic) comparison states."""
    theme.show_table(plots.style_temperatures(plots.station_table(result)))
    st.caption("Ideal (isentropic) comparison states, drawn as hollow markers on the diagrams:")
    theme.show_table(plots.style_temperatures(plots.ideal_point_table(result)))


def _render_tables(result, show_components=True):
    """Draw the station, component and conservation tables in tabs."""
    if not show_components:
        _render_station_tables(result)
        return
    stations_tab, components_tab, conservation_tab = st.tabs(
        ["Station properties", "Component performance", "Mass and energy check"]
    )
    with stations_tab:
        _render_station_tables(result)
    with components_tab:
        theme.show_table(plots.style_component_table(plots.component_table(result)))
        st.caption(
            "Work per kg of air. s_gen = s_out - s_in for each adiabatic device; it is zero only when the "
            "device's efficiency is 1. The combustor adds heat, so its entropy rise is not an entropy generation."
        )
    with conservation_tab:
        theme.show_table(plots.style_balance_rows(plots.balance_rows(result)))
        balances = result.balances
        if abs(balances.mass_relative) < MACHINE_PRECISION and abs(balances.energy_relative) < MACHINE_PRECISION:
            st.success(
                "**CONSERVED**: mass and energy balance to machine precision at this operating point.",
                icon=":material/check_circle:",
            )
        else:
            st.error("**NOT CONSERVED**: a balance residual exceeds 1e-12.", icon=":material/error:")
        st.caption(
            "Energy in = m_dot_a*(cp_c*T0 + V0^2/2000) + m_dot_f*eta_b*LHV; energy out = "
            "m_dot_out*(cp_h*T6 + V6^2/2000) + shaft loss m_dot_a*w_c*(1/eta_m - 1)."
        )


def _render_energy_flow(result):
    """Draw the Sankey diagram and its energy-closure line."""
    figure = plots.sankey_diagram(result)
    if figure is None:
        st.info(
            "**NO ENERGY-FLOW DIAGRAM**: a flow is negative at this operating point (for example the jet is slower "
            "than the flight speed, so the engine produces drag).",
            icon=":material/info:",
        )
        return
    theme.show_plotly(figure, key="sankey")
    flows = plots.energy_flows(result)
    st.caption(
        f"Fuel {flows['fuel']:,.0f} kW = jet kinetic energy {flows['jet_kinetic']:,.0f} + exhaust heat "
        f"{flows['exhaust_heat']:,.0f} + combustion loss {flows['combustion_loss']:,.0f} + shaft loss "
        f"{flows['shaft_loss']:,.0f} kW (closure residual {flows['residual']:.1e} kW). The compressor work is "
        "drawn twice: it leaves the turbine and returns to the gas through the compressor."
    )


def render_engine_component(bench, design, throttle, running):
    """Draw the animated engine with its gauges (spool-up playback runs in the browser).

    Inputs:
        bench: ui.state.Bench whose engine this is.
        design: EngineInputs at the design (full-throttle) settings.
        throttle: throttle setting [%].
        running: whether the engine is started.
    """
    _render_engine_component(bench, design, throttle, running, time.time())


@st.cache_data(max_entries=PLAYBACK_CACHE_ENTRIES, show_spinner=False)
def _scripted_history(design_values, tau):
    """Integrate the scripted idle -> max -> cruise run once per design and tau (RK45)."""
    design = EngineInputs(**dict(design_values))
    return simulate_rk45(design, SCRIPTED_THROTTLE_SCHEDULE, SCRIPTED_DURATION, tau=tau)


def render_time_history(bench, design):
    """Draw the SPEC 8.4 time history: thrust, T4, fuel flow and air flow against time."""
    tau = bench.spool_tau()
    history = _scripted_history(tuple(sorted(asdict(design).items())), tau)
    st.subheader("Time history: idle, maximum, cruise")
    theme.show_plotly(plots.time_history_figure(history, SCRIPTED_THROTTLE_SCHEDULE), key="time_history")
    schedule = ", ".join(f"{100 * throttle:.0f} % at {start:g} s" for start, throttle in SCRIPTED_THROTTLE_SCHEDULE)
    st.caption(
        f"Scripted throttle: {schedule}; tau = {tau:g} s; integrated with solve_ivp (RK45). Each instant is a "
        "steady cycle at the current T4 and air flow (quasi-steady). The same run plays on the engine above."
    )


def render_operating_point(design, throttle, running, show_components=True, show_energy=True):
    """Draw warnings, performance, diagrams, energy flow and tables for the steady operating point.

    Inputs:
        design: EngineInputs at the design (full-throttle) settings.
        throttle: throttle setting [%].
        running: whether the engine is started.
        show_components: False hides the component table (its efficiencies and s_gen
            would give away the Engine Diagnosis answer).
        show_energy: False hides the energy-flow Sankey diagram.
    Output:
        CycleResult of the steady operating point, or None when the engine is stopped.
    """
    if not running:
        st.info(
            "**ENGINE STOPPED**: set up the flight conditions and engine in the sidebar, then press START ENGINE.",
            icon=":material/power_settings_new:",
        )
        return None

    result = run_cycle(operating_inputs(design, throttle))
    computable = plots.finite_result(result)
    st.caption(
        "The engine view and gauges play the spool-up in real time (quasi-steady model). Everything below is the "
        "steady operating point at the current throttle, where the spool-up ends."
    )

    st.subheader("Warnings")
    render_warnings(result)
    if not computable:
        return result

    st.subheader("Performance")
    _render_metrics(result)

    st.subheader("Thermodynamic diagrams")
    ts_column, pv_column = st.columns(2)
    with ts_column:
        theme.show_plotly(plots.ts_diagram(result), key="ts_diagram")
    with pv_column:
        theme.show_plotly(plots.pv_diagram(result), key="pv_diagram")
    st.caption(
        "Points along each process are colored by temperature (blue = cold, orange, white-hot). "
        "Hover for state properties. Dotted lines on the T-s diagram are the isentropes to 3s, 5s and 6s."
    )

    if show_energy:
        st.subheader("Energy flow")
        _render_energy_flow(result)

    st.subheader("Stations and components" if show_components else "Station properties")
    _render_tables(result, show_components)
    return result
