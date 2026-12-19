"""The three experience levels: Explorer, Pilot and Engineer (SPEC 14.2).

One physics model serves every level; a level only changes the pages, the
controls, the vocabulary and the units. This module holds:
 - the level keys and which controls each level shows (LEVEL_CONTROLS),
 - every page of the app, and which pages each level's menu lists (LEVEL_PAGES),
 - level_design(): a mission's or the simulator's engine at a level: controls the level
   hides run at their SPEC 4.2 defaults. The current engine, which all levels share,
   keeps its own values instead (ui/current_engine.py, SPEC 18.4).
 - small session-state helpers: the level lives in st.session_state and in the
   URL query string (?level=...), so a link opens the right level.
"""

from dataclasses import dataclass, replace

import streamlit as st

from thermo.constants import SPOOL_TAU_DEFAULT
from ui.state import CONTROL_DEFAULTS, INPUT_DEFAULTS

EXPLORER = "explorer"
PILOT = "pilot"
ENGINEER = "engineer"
LEVEL_KEYS = (EXPLORER, PILOT, ENGINEER)
LEVEL_ICONS = {EXPLORER: ":material/explore:", PILOT: ":material/flight:", ENGINEER: ":material/engineering:"}

STATE_KEY = "tc_level"  # canonical level in session state (None until one is picked)
WIDGET_KEY = "level_choice"  # the level selector in the top bar
SWITCHED_KEY = "tc_level_switched"  # set by the switcher; app.py then moves to the matching page
QUERY_KEY = "level"  # URL query parameter

ALL_CONTROLS = frozenset(CONTROL_DEFAULTS)
LEVEL_CONTROLS = {
    EXPLORER: frozenset({"throttle"}),
    PILOT: frozenset({"throttle", "altitude", "V0", "delta_T_amb", "r_p"}),
    ENGINEER: ALL_CONTROLS,
}


@dataclass(frozen=True)
class PageSpec:
    """One page of the app.

    Fields:
        key: page key used in LEVEL_PAGES.
        path: page script (None for the home page, which app.py draws itself).
        title: page title (top bar and browser tab).
        icon: Material icon.
        role: pages with the same role replace each other when the level changes
            (for example the three engine pages).
    """

    key: str
    path: str | None
    title: str
    icon: str
    role: str


PAGES = {
    spec.key: spec
    for spec in (
        PageSpec("home", None, "Main menu", ":material/home:", "home"),
        PageSpec("engine_lab", "ui/pages/engine_lab.py", "Engine Lab", ":material/precision_manufacturing:", "engine_lab"),
        PageSpec("explorer_engine", "ui/pages/explorer_engine.py", "Explore the Engine", ":material/rocket_launch:",
                 "engine"),
        PageSpec("pilot_engine", "ui/pages/pilot_engine.py", "Fly the Engine", ":material/flight:", "engine"),
        PageSpec("free_play", "ui/pages/free_play.py", "Free Play", ":material/tune:", "engine"),
        PageSpec("part", "ui/pages/part.py", "Engine Parts", ":material/category:", "part"),
        PageSpec("missions", "ui/pages/missions.py", "Missions", ":material/flag:", "missions"),
        PageSpec("explorer_missions", "ui/pages/explorer_missions.py", "Missions", ":material/flag:", "missions"),
        PageSpec("pilot_missions", "ui/pages/pilot_missions.py", "Missions", ":material/flag:", "missions"),
        PageSpec("test_flight", "ui/pages/test_flight.py", "Test Flight", ":material/flight_takeoff:", "flight"),
        PageSpec("failures", "ui/pages/failure_modes.py", "Failure Modes", ":material/report:", "failures"),
        PageSpec("failure_simulator", "ui/pages/failure_simulator.py", "Failure Simulator", ":material/science:",
                 "simulator"),
        PageSpec("budget", "ui/pages/budget.py", "Budget Engine", ":material/savings:", "budget"),
        PageSpec("comparison", "ui/pages/comparison.py", "Comparison Lab", ":material/compare_arrows:", "comparison"),
        PageSpec("theory", "ui/pages/theory.py", "Theory & Assumptions", ":material/menu_book:", "theory"),
        PageSpec("validation", "ui/pages/validation.py", "Validation", ":material/verified:", "validation"),
        PageSpec("glossary", "ui/pages/glossary.py", "Glossary", ":material/dictionary:", "glossary"),
    )
}
LEVEL_PAGES = {
    EXPLORER: ("home", "engine_lab", "explorer_engine", "part", "explorer_missions", "test_flight", "failures", "glossary"),
    PILOT: ("home", "engine_lab", "pilot_engine", "part", "pilot_missions", "test_flight", "failures", "failure_simulator", "budget",
            "glossary"),
    ENGINEER: ("home", "engine_lab", "free_play", "part", "missions", "test_flight", "failures", "failure_simulator", "budget", "comparison",
               "theory", "validation", "glossary"),
}
ENGINEER_MENU_CARDS = ("engine_lab", "free_play", "missions", "test_flight", "failures", "failure_simulator", "budget", "comparison",
                       "theory", "validation")  # SPEC 8.1 plus Phase 10, Test Flight (SPEC 17) and the Engine Lab (SPEC 18)


# --- Pure helpers -------------------------------------------------------------------------------


def valid_level(value):
    """Return value if it is a level key, else None."""
    return value if value in LEVEL_KEYS else None


def resolve_level(session_value, query_value):
    """Return the level to use: the session's choice, else the URL's ?level=, else None (not picked yet)."""
    return valid_level(session_value) or valid_level(query_value)


def owner_level(page_key):
    """Return the level whose menu holds a page, or None for pages every level shares (home, glossary)."""
    owners = [level for level in LEVEL_KEYS if page_key in LEVEL_PAGES[level]]
    return owners[0] if len(owners) == 1 else None


def counterpart(page_key, level):
    """Return the page a level shows in place of `page_key` (same role, else the home page)."""
    if page_key in LEVEL_PAGES[level]:
        return page_key
    role = PAGES[page_key].role
    return next((key for key in LEVEL_PAGES[level] if PAGES[key].role == role), "home")


def shown_controls(level):
    """Return the control names a level shows (all of them for Engineer, or when no level is set)."""
    return LEVEL_CONTROLS.get(level, ALL_CONTROLS)


def level_design(design, level):
    """Return a mission's engine as a level runs it (for the current engine: ui.current_engine.design).

    Inputs:
        design: EngineInputs set by the mission's or the simulator's bench.
        level: level key (None counts as Engineer).
    Output:
        EngineInputs with every input the level hides set to its SPEC 4.2 default;
        the inputs it shows are kept.
    """
    shown = shown_controls(level)
    hidden = {name: default for name, default in INPUT_DEFAULTS.items() if name not in shown}
    return replace(design, **hidden) if hidden else design


def level_tau(tau, level):
    """Return the spool time constant a mission runs [s]: the bench's value only where tau is shown."""
    return tau if "tau" in shown_controls(level) else SPOOL_TAU_DEFAULT


# --- Session state ----------------------------------------------------------------------------------


def current():
    """Return the level in session state, or None if none has been picked."""
    return valid_level(st.session_state.get(STATE_KEY))


def set_level(level):
    """Set the level (from a callback or before the switcher is drawn)."""
    st.session_state[STATE_KEY] = valid_level(level)
    st.session_state[WIDGET_KEY] = valid_level(level)


def sync():
    """Resolve the level for this run from session state or the URL, and store it.

    Output:
        Level key, or None when the visitor has not picked one yet.
    """
    level = resolve_level(st.session_state.get(STATE_KEY), st.query_params.get(QUERY_KEY))
    st.session_state[STATE_KEY] = level
    st.session_state[WIDGET_KEY] = level  # re-assigned every run, so the switcher keeps it on every page
    return level


def write_query(level):
    """Put the level in the URL query string (removed while no level is picked)."""
    if level is None:
        if QUERY_KEY in st.query_params:
            del st.query_params[QUERY_KEY]
    elif st.query_params.get(QUERY_KEY) != level:
        st.query_params[QUERY_KEY] = level


def on_switch():
    """Switcher callback: adopt the chosen level and ask app.py to move to the matching page."""
    st.session_state[STATE_KEY] = valid_level(st.session_state.get(WIDGET_KEY))
    st.session_state[SWITCHED_KEY] = True


def pick(level):
    """Level-card callback on the first screen: adopt the level."""
    set_level(level)
