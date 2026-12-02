"""Badges (SPEC 14.3): earned in this browser session only, never stored anywhere else.

The keys live in one session-state set shared by the part pages (Engine Expert) and
the missions (Engine Builder, Fuel Expert, Cool-Headed Pilot).
"""

import streamlit as st

BADGES_KEY = "tc_badges"  # session state: set of earned badge keys (also used by ui/part_view.py)
ORDER = ("engine_builder", "fuel_expert", "cool_headed", "engine_expert")  # display order (SPEC 14.3)


def award(key):
    """Add a badge to this session's set."""
    st.session_state[BADGES_KEY] = set(st.session_state.get(BADGES_KEY, set())) | {key}


def earned():
    """Return the set of badge keys earned in this session."""
    return set(st.session_state.get(BADGES_KEY, set()))
