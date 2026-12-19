"""Validation page (SPEC 8.8): the Section 6 checks, run live and cached.

The checks are the same functions that write results/validation_report.md
(analysis/validation.py), run here in memory. The first visit on a server runs them
(a few seconds); the results are then cached, so later visits on Streamlit Community
Cloud are instant. "Run the checks again" clears the cache and reruns them.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analysis import validation
from ui import theme

STATUS = {  # status -> (Streamlit callout, label, icon)
    validation.PASS: (st.success, "PASS", ":material/check_circle:"),
    validation.FAIL: (st.error, "FAIL", ":material/error:"),
    validation.SKIPPED: (st.info, "PENDING", ":material/pending:"),
}
OPTIMUM_CURVE_POINTS = 200
TEXTBOOK_ITEM = 7  # SPEC 6.7, the first tab so the book comparison is in view (after any check that does not pass)


@st.cache_data(show_spinner="Running the SPEC Section 6 checks (a few seconds, once per server)...")
def run_checks():
    """Run every Section 6 check (cached across sessions on this server)."""
    return validation.run_all_checks()


def _rerun_checks():
    """Button callback: drop the cached results so the checks run again."""
    run_checks.clear()


def _table_frame(table):
    """Turn a validation Table into a DataFrame of formatted strings."""
    rows = [[validation.format_cell(value, spec) for value, spec in zip(row, table.formats)] for row in table.rows]
    return pd.DataFrame(rows, columns=list(table.columns))


def _optimum_figure(result):
    """Plot the analytical r_p,opt curve against T4 with the numerical optima on top."""
    rows = result.tables[0].rows
    T4 = np.array([row[0] for row in rows])
    T2 = rows[0][1]
    curve_T4 = np.linspace(T4.min(), T4.max(), OPTIMUM_CURVE_POINTS)
    figure = go.Figure()
    figure.add_trace(go.Scatter(x=curve_T4, y=[validation.optimal_pressure_ratio(T, T2) for T in curve_T4], mode="lines",
                                name="analytical (T4/T2)^(k/(2(k-1)))", line={"color": theme.SERIES[0], "width": 2}))
    figure.add_trace(go.Scatter(x=T4, y=[row[3] for row in rows], mode="markers", name="numerical (minimize_scalar)",
                                marker={"size": 10, "color": theme.SERIES[1], "line": {"color": theme.SURFACE, "width": 2}}))
    figure.update_layout(theme.plotly_layout(
        height=360, title={"text": "Optimal pressure ratio: numerical vs analytical", "font": {"color": theme.INK_PRIMARY}},
        legend={"orientation": "h", "y": -0.25, "font": {"color": theme.INK_SECONDARY}}))
    figure.update_xaxes(title_text="Turbine inlet temperature T4 [K]")
    figure.update_yaxes(title_text="r_p,opt [-]")
    return figure


def _brayton_figure(result):
    """Plot the ideal Brayton efficiency against r_p with the model's values on top."""
    rows = result.tables[0].rows
    curve = np.linspace(1.5, 42.0, OPTIMUM_CURVE_POINTS)
    figure = go.Figure()
    figure.add_trace(go.Scatter(x=curve, y=[validation.brayton_efficiency(r) for r in curve], mode="lines",
                                name="1 - 1/r_p^((k-1)/k)", line={"color": theme.SERIES[0], "width": 2}))
    figure.add_trace(go.Scatter(x=[row[0] for row in rows], y=[row[2] for row in rows], mode="markers",
                                name="model eta_th", marker={"size": 9, "color": theme.SERIES[1],
                                                             "line": {"color": theme.SURFACE, "width": 2}}))
    figure.update_layout(theme.plotly_layout(
        height=360, title={"text": "Ideal Brayton efficiency: model vs closed form", "font": {"color": theme.INK_PRIMARY}},
        legend={"orientation": "h", "y": -0.25, "font": {"color": theme.INK_SECONDARY}}))
    figure.update_xaxes(title_text="Compressor pressure ratio r_p [-]")
    figure.update_yaxes(title_text="Thermal efficiency [-]")
    return figure


st.title("Validation")
st.caption(
    "The SPEC Section 6 checks, run live from analysis/validation.py (the same code that writes "
    "results/validation_report.md). Balances are recomputed from the final station states, independently of the "
    "model's own residuals."
)
st.button("Run the checks again", key="btn_rerun_checks", on_click=_rerun_checks,
          **theme.button_icon(":material/refresh:"))
results = run_checks()

passed = sum(result.status == validation.PASS for result in results)
pending = sum(result.status == validation.SKIPPED for result in results)
st.subheader("Summary")
st.markdown(f"**{passed} of {len(results)} checks pass**" + (f", {pending} pending" if pending else "") + ".")
summary = pd.DataFrame(
    [{"Item": result.item, "Check": result.title, "Status": STATUS[result.status][1], "Result": result.summary}
     for result in results]
).set_index("Item")
theme.show_table(summary)

ordered = sorted(results, key=lambda result: (result.status == validation.PASS, result.item != TEXTBOOK_ITEM, result.item))
with st.container(key="kb_tabs_checks"):
    tabs = st.tabs([f"{result.item}. {result.title}: {STATUS[result.status][1]}" for result in ordered])
for tab, result in zip(tabs, ordered):
    callout, label, icon = STATUS[result.status]
    with tab:
        callout(f"**{label}**: {result.summary}", icon=icon)
        st.markdown(f"**Criterion:** {result.criterion}")
        if result.status == validation.SKIPPED:
            st.markdown(
                "The textbook reference case (Borgnakke & Sonntag, 10th ed.) is **pending**: enter the book's numbers "
                "in `analysis/textbook_case.py` and this check runs automatically."
            )
        for table in result.tables:
            st.caption(table.title)
            theme.show_table(_table_frame(table), hide_index=True)
        if result.item == 5:
            theme.show_plotly(_brayton_figure(result), key="validation_brayton")
        if result.item == 6:
            theme.show_plotly(_optimum_figure(result), key="validation_optimum")
        for note in result.notes:
            st.caption(note)
