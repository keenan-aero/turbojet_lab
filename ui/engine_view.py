"""Shared engine view for Free Play and Missions (SPEC 8.2).

Shows gauges, the warning panel, headline performance, the T-s and P-v diagrams,
and the station, component and conservation tables for the current operating point.
The animated cross-section and the Sankey diagram arrive in Phase 4.
"""

import streamlit as st

from thermo import run_cycle
from thermo.checks import SEVERITY_CAUTION, SEVERITY_CRITICAL
from ui import plots, theme
from ui.controls import ambient_caption
from ui.operating import ambient_state, operating_inputs

SEVERITY_ORDER = {SEVERITY_CRITICAL: 0, SEVERITY_CAUTION: 1}
MACHINE_PRECISION = 1e-12  # -, relative residual counted as exact conservation
GAUGE_KEYS = ("gauge_thrust", "gauge_t4", "gauge_fuel", "gauge_rp", "gauge_tsfc")
METRICS_PER_ROW = 4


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


def _render_gauges(design, result, ambient_T):
    """Draw the five gauges in a row (they stack on narrow screens)."""
    figures = plots.gauges(design, result, ambient_T)
    for column, figure, key in zip(st.columns(len(figures)), figures, GAUGE_KEYS):
        with column:
            theme.show_plotly(figure, key=key)


def _render_metrics(result):
    """Draw the headline performance numbers."""
    rows = plots.performance_summary(result)
    for start in range(0, len(rows), METRICS_PER_ROW):
        for column, (label, value, help_text) in zip(st.columns(METRICS_PER_ROW), rows[start : start + METRICS_PER_ROW]):
            column.metric(label, value, help=help_text)


def _render_tables(result):
    """Draw the station, component and conservation tables in tabs."""
    stations_tab, components_tab, conservation_tab = st.tabs(
        ["Station properties", "Component performance", "Mass and energy check"]
    )
    with stations_tab:
        theme.show_table(plots.style_temperatures(plots.station_table(result)))
        st.caption("Ideal (isentropic) comparison states, drawn as hollow markers on the diagrams:")
        theme.show_table(plots.style_temperatures(plots.ideal_point_table(result)))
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


def render_engine_view(design, throttle, running):
    """Draw the instruments for the current operating point.

    Inputs:
        design: EngineInputs at the design (full-throttle) settings.
        throttle: throttle setting [%].
        running: whether the engine is started.
    Output:
        CycleResult of the running engine, or None when it is stopped.
    """
    T0, P0 = ambient_state(design)
    result = run_cycle(operating_inputs(design, throttle)) if running else None
    computable = result is not None and plots.finite_result(result)

    _render_gauges(design, result if computable else None, T0)
    st.caption(ambient_caption(T0, P0))

    if not running:
        st.info(
            "**ENGINE STOPPED**: set up the flight conditions and engine in the sidebar, then press START ENGINE.",
            icon=":material/power_settings_new:",
        )
        return None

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

    st.subheader("Stations and components")
    _render_tables(result)
    return result
