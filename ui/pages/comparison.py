"""Comparison Lab (SPEC 8.6). Built in Phase 5."""

import streamlit as st

from ui import state
from ui.pages.placeholder import render_placeholder

render_placeholder(
    "Comparison Lab",
    5,
    "Side-by-side metrics, absolute and percent differences, and overlaid T-s diagrams for two or more saved "
    "cases or preset comparisons.",
)
cases = state.saved_cases()
st.write(f"Cases saved from Free Play this session: **{len(cases)}**")
for case in cases:
    st.write(f"- {case['label']}")
