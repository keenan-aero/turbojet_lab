"""The app shell (SPEC 18.3): top bar, splash, footer, and the page layouts built on them.

The bar is made of ordinary Streamlit links and widgets, so moving between pages keeps the
session and everything works from the keyboard. ui/style.py gives it its look, and folds the
navigation into one "Menu" button on narrow screens.
"""

from contextlib import contextmanager

import streamlit as st

from ui import content, current_engine, home, levels, style, theme

NAVIGATION = ("home", "engine_lab", "flight", "missions")  # roles shown in the bar, in order; the rest is under More
LAB_ROLES = ("engine", "part", "budget")  # pages reached through the Engine Lab: its link stays marked on them
TURN_KEY = "kb_menu_turn"
SPLASH_KEY = "kb_splash_shown"
FOOTER = "K.B. Aerospace is a student project by Keenan Smith and Brandon Avelar."
PANEL_SHARES = (3.1, 1.25)  # widths of the main area and the side panel


def split_pages(level):
    """Return (bar, more): the page keys of a level shown in the bar, and the others."""
    pages = levels.LEVEL_PAGES[level]
    bar = [next(key for key in pages if levels.PAGES[key].role == role) for role in NAVIGATION]
    return bar, [key for key in pages if key not in bar]


def _link(pages, key, level, current):
    """Draw one navigation link, marked when it is the page being shown."""
    within = key == "engine_lab" and levels.PAGES[current].role in LAB_ROLES
    state = "on" if key == current or within else "off"
    with st.container(key=f"kb_{state}_{key}"):
        st.page_link(pages[key], label=home.menu_label(key, level))


def _switch_level(level):
    """Menu-button callback: change level and move to the matching page."""
    levels.set_level(level)
    st.session_state[levels.SWITCHED_KEY] = True


def _turn(page_key, level):
    """Return 0 or 1, changing whenever another page or level is shown."""
    last, turn = st.session_state.get(TURN_KEY, (None, 0))
    if last != (page_key, level):
        turn = 1 - turn
        st.session_state[TURN_KEY] = ((page_key, level), turn)
    return turn


def _menu(label, turn, **options):
    """Return a popover that is closed again after each page change.

    Streamlit keeps a popover open while it stays in the same place of the page, so it is drawn
    in the other one of two places when the page changes.
    """
    places = [st.container(), st.container()]
    return places[turn].popover(label, **options)


def _engine_card(level, pages, words):
    """Draw what opens under the engine chip: the current engine and what can be done with it."""
    st.markdown(f"**{current_engine.name()}**")
    st.caption(content.fill(words["engine.about"], {"thrust": current_engine.thrust_text(level)}))
    st.page_link(pages["engine_lab"], label=words["engine.open_lab"], icon=levels.PAGES["engine_lab"].icon)
    st.button(words["engine.use_standard"], key="kb_use_standard", on_click=current_engine.use_standard,
              disabled=current_engine.is_standard())


def top_bar(pages, page_key, level):
    """Draw the bar: mark, navigation, current engine and level selector.

    Inputs:
        pages: {page key: st.Page}.
        page_key: the page being shown.
        level: level key, or None before one is picked (the bar then has no navigation).
    """
    words = content.sections("levels")
    turn = _turn(page_key, level)
    with st.container(key="kb_bar"):
        with st.container(key="kb_mark"):
            st.page_link(pages["home"], label="K.B. Aerospace")
        if level is not None:
            bar, more = split_pages(level)
            with st.container(key="kb_wide"):
                for key in bar:
                    _link(pages, key, level, page_key)
                with _menu(words["nav.more"], turn):
                    for key in more:
                        st.page_link(pages[key], label=home.menu_label(key, level), icon=pages[key].icon)
            with st.container(key="kb_engine"):
                with _menu(f"{current_engine.name()}  **{current_engine.thrust_text(level)}**", turn, help=words["engine.help"]):
                    _engine_card(level, pages, words)
        with st.container(key="kb_level"):
            st.radio(words["switcher.label"], levels.LEVEL_KEYS, format_func=lambda key: words[f"{key}.name"],
                     key=levels.WIDGET_KEY, horizontal=True, on_change=levels.on_switch, label_visibility="collapsed")
        if level is not None:
            with st.container(key="kb_small"):
                with _menu(words["nav.menu"], turn):
                    with theme.button_row("levels"):  # first, so that the level needs no scrolling
                        for key in levels.LEVEL_KEYS:
                            st.button(words[f"{key}.name"], key=f"kb_level_{key}", on_click=_switch_level, args=(key,),
                                      type="primary" if key == level else "secondary")
                    for key in (*bar, *more):
                        st.page_link(pages[key], label=home.menu_label(key, level), icon=pages[key].icon)


def splash():
    """Show the full logo for a moment, once per session."""
    slot = st.container(key="kb_splash")  # always there, so the page below keeps its place (and the 3D views their frames)
    if st.session_state.get(SPLASH_KEY):
        return
    st.session_state[SPLASH_KEY] = True
    slot.markdown(f'<div class="kb-splash" aria-hidden="true"><img src="{style.brand_url("logo_small.png")}" alt=""><i></i></div>',
                  unsafe_allow_html=True)


def footer():
    """Draw the line every page ends with."""
    st.markdown(f'<div class="kb-footer">{FOOTER}</div>', unsafe_allow_html=True)


@contextmanager
def page_frame(page_key):
    """Everything a page draws goes in here: it fades in, and the footer follows even if the page stops early."""
    with st.container(key=f"kb_page_{page_key}"):
        try:
            yield
        finally:
            footer()


def workspace(name="", first=False):
    """Return (main, side): a page's main visual area and its side panel.

    Inputs:
        name: tells the panels apart when a page has two.
        first: on phones, where the two are stacked, the panel comes first instead of last.
    """
    main, side = st.columns(PANEL_SHARES, gap="medium")
    return main, side.container(key="kb_side" + ("_first" if first else "") + (f"_{name}" if name else ""))


def card(key, title, text, page=None, label=None, icon=None):
    """Draw a card; with a page, the whole card opens it.

    Inputs:
        key: unique key. title: heading. text: Markdown (glossary marks already rendered).
        page: st.Page to open, or None. label, icon: the link's text and icon.
    """
    with st.container(key=f"kb_card_{key}"):
        st.subheader(title)
        st.markdown(text, unsafe_allow_html=True)
        if page is not None:
            st.page_link(page, label=label or f"Open {title}", icon=icon)
