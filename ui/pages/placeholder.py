"""Shared body for pages that arrive in a later build phase (SPEC Section 10)."""

import streamlit as st


def render_placeholder(title, phase, description):
    """Draw a page that says what it will contain and when.

    Inputs:
        title: page title.
        phase: build phase that delivers it, e.g. 5.
        description: what the page will do.
    """
    st.title(title)
    st.info(f"**Coming in Phase {phase}.** {description}", icon=":material/construction:")
    st.caption("Use Free Play for the working engine view in the meantime.")
