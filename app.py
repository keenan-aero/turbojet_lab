"""Jet Engine Test Cell: Streamlit entry point and main menu (SPEC 8.1 and 13).

Start the app from the repo root with:

    streamlit run app.py

Streamlit adds this file's folder (the repo root) to sys.path, so the thermo/, ui/
and analysis/ packages import directly, with no path changes. The pages live in
ui/pages/ and are registered here with st.navigation, because Streamlit only
auto-discovers a pages/ folder that sits next to the entry script.
"""

import streamlit as st

from ui import state, theme

st.set_page_config(page_title="Jet Engine Test Cell", page_icon=":material/flight_takeoff:", layout="wide")
theme.apply_css()
state.initialize()

PAGES = {
    "free_play": st.Page("ui/pages/free_play.py", title="Free Play", icon=":material/tune:"),
    "missions": st.Page("ui/pages/missions.py", title="Missions", icon=":material/flag:"),
    "comparison": st.Page("ui/pages/comparison.py", title="Comparison Lab", icon=":material/compare_arrows:"),
    "theory": st.Page("ui/pages/theory.py", title="Theory & Assumptions", icon=":material/menu_book:"),
    "validation": st.Page("ui/pages/validation.py", title="Validation", icon=":material/verified:"),
}

MENU_CARDS = (  # (page key, description, available now?)
    ("free_play", "Run the engine with every control unlocked: gauges, warnings, T-s and P-v diagrams, station and component tables.", True),
    ("missions", "Six test-cell missions scored only on engineering criteria. Arrives in Phase 5.", False),
    ("comparison", "Compare saved cases side by side, with differences and overlaid T-s diagrams. Arrives in Phase 5.", False),
    ("theory", "Every governing equation and modeling assumption. Arrives in Phase 5.", False),
    ("validation", "Live mass, energy and second-law checks against analytical results. Arrives in Phase 5.", False),
)
CARDS_PER_ROW = 3


def main_menu():
    """Draw the title screen with a card for each mode (SPEC 8.1)."""
    st.title("Jet Engine Test Cell")
    st.caption("AME 310 Engineering Thermodynamics virtual laboratory, USC, Fall 2026")
    st.write(
        "A turbojet modeled as a chain of steady-state steady-flow devices: diffuser, compressor, combustor, "
        "turbine and nozzle. The thermodynamic model is the engine, this interface is the laboratory, and the "
        "missions are the game."
    )
    for start in range(0, len(MENU_CARDS), CARDS_PER_ROW):
        columns = st.columns(CARDS_PER_ROW)
        for column, (key, description, available) in zip(columns, MENU_CARDS[start : start + CARDS_PER_ROW]):
            page = PAGES[key]
            with column.container(border=True):
                st.subheader(page.title)
                st.write(description)
                st.page_link(page, label=f"Open {page.title}" if available else "Preview", icon=page.icon)
    st.caption("The sidebar also lists every page.")


navigation = st.navigation(
    [st.Page(main_menu, title="Main menu", icon=":material/home:", default=True), *PAGES.values()]
)
navigation.run()
