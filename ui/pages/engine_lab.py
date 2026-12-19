"""Engine Lab (SPEC 18.5): everything about the current engine in one place, at every level.

The live cutaway is the main area: clicking a part opens its page. Beside it are the engine's
specs and the level's tools. Below, the chooser that installs another engine.
"""

import streamlit as st

from ui import (content, controls, current_engine, engine_diagram, engine_view, explorer_missions, flight, flight_engines, home,
                level_missions, levels, parts, shell, state)

LEVEL = levels.current() or levels.ENGINEER
ENGINE_PAGES = {levels.EXPLORER: "explorer_engine", levels.PILOT: "pilot_engine", levels.ENGINEER: "free_play"}


def _build_engine():
    """Button callback: open the Build the Engine mission."""
    level_missions.start(levels.EXPLORER, "build_engine", explorer_missions.SET_UPS["build_engine"])
    home.go("explorer_missions")


def _tool(words, name, action, args=(), primary=False):
    """Draw one tool: its title, a line about it and the button that opens it."""
    with st.container(key=f"kb_tool_{name}"):
        st.markdown(f"**{words[f'{name}.title']}**")
        st.caption(words[f"{name}.text"])
        st.button(words[f"{name}.link"], key=f"lab_{name}", on_click=action, args=args,
                  type="primary" if primary else "secondary")


words = content.sections("engine_lab", LEVEL)
flight_words = flight.words(LEVEL)
bench = state.FREE_PLAY
design, tau = current_engine.design(LEVEL), current_engine.tau()

st.title(words["title"])
current_engine.render_note(LEVEL, "lab")
main, side = shell.workspace()
with main:
    st.markdown(content.render(words["intro"], LEVEL), unsafe_allow_html=True)
    interactive = engine_diagram.interaction(LEVEL, mode="map", values=engine_view.part_values(design))
    engine_view.render_engine_component(bench, design, bench.throttle_percent(), bench.is_running(), level=LEVEL, panels=[],
                                        tau=tau, key="engine_lab", interactive=interactive, gauges=False,
                                        fuel_price=controls.fuel_price() if LEVEL == levels.PILOT else None)
    st.subheader(words["parts.title"])
    engine_view.render_part_buttons(LEVEL, "lab", None, parts.request_page, words["parts.intro"])
    st.subheader(words["choose.title"])
    flight_engines.render_choice(LEVEL, flight_words, key="lab")
with side:
    st.subheader(words["spec.title"])
    st.markdown(f"**{current_engine.name()}**")
    with st.container(key="kb_key_lab"):
        flight_engines.render_spec_cells(design, current_engine.static_point(design)[0] or 0.0, LEVEL, flight_words, per_row=2)
    st.subheader(words["tools.title"])
    _tool(words, "run", home.go, (ENGINE_PAGES[LEVEL],), primary=True)
    if "lab.title" in words:
        _tool(words, "lab", parts.request_page, ("combustor",))
    if "budget.title" in words:
        _tool(words, "budget", home.go, ("budget",))
    if "build.title" in words:
        _tool(words, "build", _build_engine)
