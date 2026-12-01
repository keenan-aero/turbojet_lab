"""The parts of the engine, their pages and their order (SPEC 15.2 and 15.3).

Seven parts are interactive: the five the air flows through (inlet, compressor,
combustor, turbine, nozzle) plus the shaft and the fuel line. Previous/Next on the
part pages follow the air's path; the shaft and the fuel line are side parts that
link back to the part they serve (the turbine drives the shaft, the fuel line feeds
the combustor).

The pure helpers come first; the Streamlit session helpers at the end keep the
focused part and the part page's part in session state and in the URL (?part=).
"""

from dataclasses import dataclass

import streamlit as st

from ui import content

AIR_PATH = ("inlet", "compressor", "combustor", "turbine", "nozzle")
SIDE_PARTS = {"shaft": "turbine", "fuel_line": "combustor"}  # side part -> the part its page links back to
PART_KEYS = AIR_PATH + tuple(SIDE_PARTS)

QUERY_KEY = "part"  # URL query parameter of the part page
STATE_KEY = "tc_part"  # the part the part page shows
FOCUS_KEY = "tc_focus"  # the part focused on the engine view (shared by the engine pages)
NAVIGATE_KEY = "tc_go_part"  # set by an "Explore" click; app.py then opens the part page


@dataclass(frozen=True)
class Part:
    """One interactive part.

    Fields:
        key: part key (PART_KEYS).
        term: glossary key for its names and definitions.
        component: thermo component name (COMPONENT_NAMES) or None.
        station_in, station_out: stations before and after it (None for side parts).
        efficiency: the EngineInputs efficiency field that belongs to it, or None.
        limits: thermo/checks.py warning codes about this part.
    """

    key: str
    term: str
    component: str | None
    station_in: str | None
    station_out: str | None
    efficiency: str | None
    limits: tuple


PARTS = {
    part.key: part
    for part in (
        Part("inlet", "intake", "diffuser", "0", "2", "eta_d", ()),
        Part("compressor", "compressor", "compressor", "2", "3", "eta_c", ("compressor_discharge_hot",)),
        Part("combustor", "combustor", "combustor", "3", "4", "eta_b",
             ("fuel_air_above_stoichiometric", "turbine_near_limit", "turbine_overtemperature")),
        Part("turbine", "turbine", "turbine", "4", "5", "eta_t", ("turbine_near_limit", "turbine_overtemperature")),
        Part("nozzle", "nozzle", "nozzle", "5", "6", "eta_n", ("no_nozzle_pressure_ratio",)),
        Part("shaft", "shaft", None, None, None, "eta_m", ()),
        Part("fuel_line", "fuel_line", None, None, None, None, ("fuel_air_above_stoichiometric",)),
    )
}


# --- Pure helpers -------------------------------------------------------------------------------


def valid_part(value):
    """Return value if it is a part key, else None."""
    return value if value in PARTS else None


def previous_part(key):
    """Return the part before `key` on the air's path, or None (first part, or a side part)."""
    if key not in AIR_PATH:
        return None
    index = AIR_PATH.index(key)
    return AIR_PATH[index - 1] if index > 0 else None


def next_part(key):
    """Return the part after `key` on the air's path, or None (last part, or a side part)."""
    if key not in AIR_PATH:
        return None
    index = AIR_PATH.index(key)
    return AIR_PATH[index + 1] if index + 1 < len(AIR_PATH) else None


def back_part(key):
    """Return the part a side part's page links back to, or None for parts on the air's path."""
    return SIDE_PARTS.get(key)


def names(key, level):
    """Return (name, real name) for a part at a level.

    Explorer: the friendly name and the real one ("The Squeezer", "compressor").
    Pilot and Engineer: the real name, capitalized, and "".
    """
    entry = content.glossary()[PARTS[key].term]
    if level == "explorer" and entry.get("explorer_name"):
        return entry["explorer_name"], entry["term"]
    return entry["term"][:1].upper() + entry["term"][1:], ""


def label(key, level):
    """Return a one-line part name: "The Squeezer (compressor)" or "Compressor"."""
    name, real = names(key, level)
    return f"{name} ({real})" if real else name


def text(key, level):
    """Return the part page's sections for a level: content/<level>/parts/<key>.md."""
    return content.sections(f"parts/{key}", level)


def summary(key, level, values=None):
    """Return the short summary shown when a part is focused (plain text, glossary marks removed).

    values fills the summary's {placeholders} (for example {r_p}).
    """
    return content.plain(text(key, level)["summary"], values)


# --- Session state ------------------------------------------------------------------------------


def focused():
    """Return the part focused on the engine view, or None."""
    return valid_part(st.session_state.get(FOCUS_KEY))


def set_focus(key):
    """Focus a part on the engine view (None clears the focus)."""
    st.session_state[FOCUS_KEY] = valid_part(key)


def request_page(key):
    """Ask app.py to open a part's page on the next run (safe inside widget callbacks)."""
    if valid_part(key):
        st.session_state[NAVIGATE_KEY] = key
        st.session_state[STATE_KEY] = key


def take_page_request():
    """Return the part whose page was requested (once), or None."""
    return valid_part(st.session_state.pop(NAVIGATE_KEY, None))


def current():
    """Return the part page's part: session state, else ?part=, else the first part of the air's path."""
    return (valid_part(st.session_state.get(STATE_KEY)) or valid_part(st.query_params.get(QUERY_KEY))
            or AIR_PATH[0])


def show(key):
    """Make `key` the part page's part (from a callback, or before the page draws)."""
    if valid_part(key):
        st.session_state[STATE_KEY] = key


def write_query(key):
    """Put the part in the URL (?part=...) so the page can be shared."""
    if key is None:
        if QUERY_KEY in st.query_params:
            del st.query_params[QUERY_KEY]
    elif st.query_params.get(QUERY_KEY) != key:
        st.query_params[QUERY_KEY] = key


def handle_engine_event(event):
    """Apply a click from the engine component (ui.tc_component.show on_event).

    Events:
        {"event": "focus", "part": key or None}: focus a part (None clears it).
        {"event": "open", "part": key}: open that part's page.
    """
    kind = event.get("event")
    if kind == "focus":
        set_focus(event.get("part"))
    elif kind == "open":
        set_focus(event.get("part"))
        request_page(event.get("part"))
