"""Home pages: the level picker and each level's home (SPEC 8.1 and 14.2).

A first visit shows only the picker: three large cards, one per level. Once a level
is chosen, the home page is that level's menu. The Engineer home is the original
main menu, with a card for each of the five Engineer pages. All text comes from the
content/ files.
"""

import streamlit as st

from ui import content, levels, theme

CARDS_PER_ROW = 3


def render_picker():
    """Draw the first screen: the title and one card per level."""
    words = content.sections("levels")
    st.title(words["picker.title"])
    st.caption(words["picker.caption"])
    st.write(words["picker.intro"])
    for column, level in zip(st.columns(len(levels.LEVEL_KEYS)), levels.LEVEL_KEYS):
        name = words[f"{level}.name"]
        with column.container(border=True):
            st.subheader(name)
            st.markdown(f"**{words[f'{level}.tagline']}**")
            st.write(words[f"{level}.audience"])
            st.button(
                f"Start as {name}",
                key=f"pick_{level}",
                type="primary",
                on_click=levels.pick,
                args=(level,),
                **theme.button_icon(levels.LEVEL_ICONS[level]),
            )


def _render_cards(cards, pages):
    """Draw page cards in rows: each card is (page key, title, text)."""
    for start in range(0, len(cards), CARDS_PER_ROW):
        for column, (key, title, text) in zip(st.columns(CARDS_PER_ROW), cards[start : start + CARDS_PER_ROW]):
            page = pages[key]
            with column.container(border=True):
                st.subheader(title)
                st.markdown(text, unsafe_allow_html=True)
                st.page_link(page, label=f"Open {title}", icon=page.icon)


def render_engineer_home(pages):
    """Draw the Engineer home: the SPEC 8.1 main menu."""
    words = content.sections("home", levels.ENGINEER)
    st.title(words["title"])
    st.caption(words["caption"])
    st.write(words["intro"])
    cards = [(key, levels.PAGES[key].title, words[f"card.{key}"]) for key in levels.ENGINEER_MENU_CARDS]
    _render_cards(cards, pages)
    st.caption(words["footer"])


def render_level_home(level, pages):
    """Draw the Explorer or Pilot home: title, introduction and a card per page."""
    words = content.sections("home", level)
    st.title(words["title"])
    st.markdown(content.render(words["intro"], level), unsafe_allow_html=True)
    cards = [
        (key, words[f"card.{key}.title"], content.render(words[f"card.{key}.text"], level))
        for key in levels.LEVEL_PAGES[level]
        if key != "home"
    ]
    _render_cards(cards, pages)
    st.caption(content.render(words["more"], level), unsafe_allow_html=True)


def menu_label(page_key, level):
    """Return how a level's sidebar menu names a page."""
    if page_key == "home":
        return "Main menu" if level == levels.ENGINEER else "Home"
    if level in (levels.EXPLORER, levels.PILOT):
        words = content.sections("home", level)
        return words.get(f"card.{page_key}.title", levels.PAGES[page_key].title)
    return levels.PAGES[page_key].title


def render(pages):
    """Draw the home page for the current level (the picker when none is chosen)."""
    level = levels.current()
    if level is None:
        render_picker()
    elif level == levels.ENGINEER:
        render_engineer_home(pages)
    else:
        render_level_home(level, pages)
