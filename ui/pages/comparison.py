"""Comparison Lab (SPEC 8.6): compare two or more operating points side by side.

Presets (sea level vs 11 km cruise, cold-air vs two-gas, compressor efficiency
0.85 vs 0.70) or cases saved in Free Play. The first case is the baseline. Every
metric shows each case's value and its absolute and percent difference from the
baseline; the T-s diagrams are overlaid; and one line per case explains the biggest
difference physically.
"""

import streamlit as st

from ui import comparison, layout, state, theme

SAVED_OPTION = "Saved cases from Free Play"

st.title("Comparison Lab")
st.caption(
    "Every case is evaluated at its steady operating point. The first case is the baseline; differences are case "
    "minus baseline."
)

choice = st.radio("Compare", [*comparison.PRESETS, SAVED_OPTION], key="comparison_choice", horizontal=True)
if choice == SAVED_OPTION:
    saved = state.saved_cases()
    labels = [case["label"] for case in saved]
    if len(saved) < 2:
        st.info(
            f"**{len(saved)} CASE(S) SAVED**: save at least two cases in Free Play (the Save as case button below the "
            "engine), or pick a preset above.",
            icon=":material/info:",
        )
        st.stop()
    picked = st.multiselect(
        f"Cases to compare (first = baseline, up to {comparison.MAX_CASES})",
        labels,
        default=labels[:2],
        max_selections=comparison.MAX_CASES,
        key="comparison_saved",
    )
    if len(picked) < 2:
        st.info("**PICK TWO OR MORE CASES** to compare.", icon=":material/info:")
        st.stop()
    cases = [comparison.case_from_saved(saved[labels.index(label)]) for label in picked]
else:
    cases = list(comparison.PRESETS[choice])

results = [comparison.steady_result(case) for case in cases]

with layout.panel("differs"):
    st.subheader("What differs most, and why")
    for case, result in zip(cases[1:], results[1:]):
        st.markdown(f"- {comparison.explanation(cases[0], case, results[0], result)}")

drawn, listed = st.columns([1.1, 1], gap="medium")
with drawn:
    st.subheader("T-s diagrams")
    theme.show_plotly(comparison.overlay_ts(cases, results), key="comparison_ts")
    st.caption("Each color is one case; the numbers are station labels. Hover a line for its state.")
with listed:
    st.subheader("Side by side")
    theme.show_table(
        comparison.comparison_table(cases, results).reset_index(),
        hide_index=True,
        column_config={"Metric": st.column_config.TextColumn("Metric", width="medium")},
        height=(len(comparison.METRICS) + 1) * 35 + 3,
    )
