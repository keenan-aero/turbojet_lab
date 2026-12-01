"""Jet Engine Test Cell: Streamlit entry point (SPEC 8.1, 13 and 14.2).

Start the app from the repo root with:

    streamlit run app.py

Streamlit adds this file's folder (the repo root) to sys.path, so the thermo/, ui/,
game/, analysis/ and realworld/ packages import directly, with no path changes. The
pages live in ui/pages/ and are registered here with st.navigation, because
Streamlit only auto-discovers a pages/ folder that sits next to the entry script.

Levels (SPEC 14.2): the first screen is the level picker (Explorer, Pilot,
Engineer). The chosen level is kept in session state and in the URL (?level=...).
Every page is registered on every run, so any link opens; the sidebar menu lists
only the current level's pages. Switching levels in the sidebar moves to the
matching page of the new level (for example Free Play -> Fly the Engine), and the
engine keeps running.

Parts (SPEC 15.2 and 15.3): an "Explore" click on the engine (in the drawing or
beside it) asks for the part page, which opens on the next run; the part is kept in
session state and in the URL (?part=...), so a part page's link can be shared. A
link to the home page with ?part= opens that part's page.
"""

import streamlit as st

from ui import content, home, levels, parts, state, theme

st.set_page_config(page_title="Jet Engine Test Cell", page_icon=":material/flight_takeoff:", layout="wide")
theme.apply_css()
state.initialize()
level = levels.sync()


def main_menu():
    """Draw the home page: the level picker, or the current level's menu (SPEC 8.1 and 14.2)."""
    home.render(PAGES)


PAGES = {
    key: st.Page(main_menu, title=spec.title, icon=spec.icon, default=True)
    if spec.path is None
    else st.Page(spec.path, title=spec.title, icon=spec.icon)
    for key, spec in levels.PAGES.items()
}
page = st.navigation(list(PAGES.values()), position="hidden")
page_key = next(key for key, candidate in PAGES.items() if candidate.url_path == page.url_path)

if level is None and page_key != "home":
    level = levels.owner_level(page_key) or levels.ENGINEER  # a direct link to a page sets its level
    levels.set_level(level)
if st.session_state.pop(levels.SWITCHED_KEY, False) and level is not None:
    target = levels.counterpart(page_key, level)
    if target != page_key:
        st.switch_page(PAGES[target])  # the matching page of the new level
requested = parts.take_page_request()
if requested is None and page_key == "home" and level is not None:
    requested = parts.valid_part(st.query_params.get(parts.QUERY_KEY))  # a shared ?part= link
if requested is not None and page_key != "part":
    parts.show(requested)
    st.switch_page(PAGES["part"])
if page_key != "part":
    parts.write_query(None)
levels.write_query(level)

with st.sidebar:
    words = content.sections("levels")
    st.radio(
        words["switcher.label"],
        levels.LEVEL_KEYS,
        format_func=lambda key: words[f"{key}.name"],
        key=levels.WIDGET_KEY,
        horizontal=True,
        on_change=levels.on_switch,
        help=words["switcher.help"],
    )
    if level is not None:
        for key in levels.LEVEL_PAGES[level]:
            st.page_link(PAGES[key], label=home.menu_label(key, level), icon=PAGES[key].icon)
        st.divider()

page.run()
