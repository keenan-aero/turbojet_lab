"""Layout pieces the pages share (SPEC 18.3): card grids, mission cards and status chips.

A grid fits as many equal-height cards per row as the width allows, so the same page works on
a wide screen and on a phone without counting columns. The look is in ui/style.py.
"""

import html
from contextlib import contextmanager

import streamlit as st

from ui import theme

DONE, TRIED, NEW = "done", "tried", "new"  # chip kinds


def grid(key, wide=False):
    """Return a container that lays its children out as equal cards. wide: fewer, wider cards."""
    return st.container(key=f"kb_{'wide' if wide else 'grid'}_{key}")


@contextmanager
def panel(key):
    """One card of a grid (not a link)."""
    with st.container(key=f"kb_panel_{key}"):
        yield


def chip(text, kind=NEW):
    """Draw a small status label. kind: DONE, TRIED or NEW."""
    st.markdown(f'<span class="kb-chip kb-chip-{kind}">{html.escape(text)}</span>', unsafe_allow_html=True)


def mission_card(key, title, text, status, kind, button, button_key, on_click=None, args=(), icon=None):
    """Draw a mission's card: title, tagline, status and its button.

    Inputs:
        key: unique key. title, text: heading and tagline (HTML from ui.content.render allowed).
        status, kind: the chip. button, button_key, on_click, args, icon: the button.
    Output:
        True on the run in which the button was pressed.
    """
    with panel(key):
        st.subheader(title)
        st.markdown(text, unsafe_allow_html=True)
        chip(status, kind)
        return st.button(button, key=button_key, type="secondary" if kind == DONE else "primary", on_click=on_click,
                         args=args, **(theme.button_icon(icon) if icon else {}))


def reading(key="text"):
    """Return a container whose text has a comfortable size and line length (SPEC 16.4)."""
    return st.container(key=f"kb_read_{key}")
