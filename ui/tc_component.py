"""The two-way browser component (SPEC 15.2 technical note).

One custom component, declared with streamlit.components.v1.declare_component and
served from ui/frontend/ (plain HTML and JavaScript, no build step). It draws the
animated engine, the Combustor Lab, the drag-and-drop boards, the "Read to me" button
and the 3D Test Flight (loaded only on its own page, with the vendored Three.js), and it
sends clicks back to Python without reloading the page, so the Streamlit session
and its state survive.

How an event travels:
    browser click -> TCHost.send({event, part, ..., seq})  (ui/frontend/host.js)
    -> Streamlit stores it as this component's value and runs the on_change
       callback before the script reruns -> take_event() hands each seq over once.

The payload is sent as one JSON string (NaN is not allowed), so the browser can
skip a payload it has already mounted.

Why declare_component: it is bidirectional on every supported Streamlit version
(1.44 and later; components v2 does not exist on 1.44), it is not deprecated, and
Streamlit serves the folder from the repository, so Streamlit Community Cloud needs
nothing extra.
"""

import json
from pathlib import Path

import streamlit as st
from streamlit.components.v1 import declare_component

FRONTEND = Path(__file__).resolve().parent / "frontend"
SEQ_SUFFIX = "__seq"  # session-state key suffix holding the last handled event's seq

_component = declare_component("tc", path=str(FRONTEND))


def payload_json(payload):
    """Return the payload as compact JSON (NaN and infinities are refused)."""
    return json.dumps(payload, allow_nan=False, separators=(",", ":"))


def take_event(key, value=None):
    """Return the component's newest event once, or None.

    Inputs:
        key: component key.
        value: the component value (default: st.session_state[key]).
    Output:
        The event dict ({"event": ..., "seq": ..., ...}) if its seq has not been
        handled yet, else None.
    """
    value = st.session_state.get(key) if value is None else value
    if not isinstance(value, dict) or "seq" not in value or "event" not in value:
        return None
    seen = key + SEQ_SUFFIX
    if st.session_state.get(seen) == value["seq"]:
        return None
    st.session_state[seen] = value["seq"]
    return value


def show(kind, payload, key, on_event=None):
    """Draw the component.

    Inputs:
        kind: "engine", "slots", "speak", "combustor", "hangar" or "flight".
        payload: JSON-serializable dict for that kind.
        key: stable widget key (keeps the same frame alive across reruns).
        on_event: function(event) called once per browser event, before the rerun
            draws the page; None for display only.
    """

    def callback():
        event = take_event(key)
        if event is not None and on_event is not None:
            on_event(event)

    _component(kind=kind, payload=payload_json(payload), key=key, default=None, on_change=callback)


def speak_button(text, key, colors, words):
    """Draw a "Read to me" button that reads `text` aloud with the browser's speech synthesis.

    Inputs:
        text: plain text to read.
        key: widget key.
        colors: theme tokens (engine_diagram.theme_colors()).
        words: {"label", "stop", "unavailable"} button texts.
    """
    show("speak", {"text": text, "colors": colors, **words}, key)
