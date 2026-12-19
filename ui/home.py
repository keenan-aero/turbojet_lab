"""The hangar home screen (SPEC 18.5), for every level and for a first visit.

The K.B. aircraft stands in the hangar and the current engine on a stand outside (the
"hangar" kind of the browser component, ui/frontend/hangar.js). The menu is beside the scene;
on a first visit it holds the three level cards of SPEC 14.2. Everything the scene opens
also has a real link below it. All text comes from the content/ files.
"""

import streamlit as st

from ui import content, current_engine, levels, style, tc_component, theme, tokens

CARDS_PER_ROW = 3
SCENE_SHARES = (2.7, 1.0)  # widths of the scene and the menu
GO_KEY = "kb_go"  # a page asked for by the scene or a button; app.py opens it
SCENE_PAGES = {"cockpit": "test_flight", "engine": "engine_lab"}  # what each clickable object opens
GROUPS = (  # the menu's groups: heading (content/levels.md) and the page roles in it
    ("menu.missions", ("missions",)),
    ("menu.engine", ("engine", "part", "budget")),
    ("menu.analyze", ("comparison", "failures", "simulator")),
    ("menu.learn", ("theory", "validation", "glossary")),
)


def go(page_key):
    """Callback: ask app.py to open a page on the next run."""
    st.session_state[GO_KEY] = page_key


def take_request():
    """Return the page asked for by go(), once, or None."""
    return st.session_state.pop(GO_KEY, None)


def on_scene_event(event):
    """A click in the scene: {"event": "open", "target": "cockpit" or "engine"}."""
    if event.get("event") == "open" and event.get("target") in SCENE_PAGES and levels.current() is not None:
        go(SCENE_PAGES[event["target"]])


def scene_payload(level):
    """Return the payload of the hangar scene."""
    words = content.sections("levels")
    labels = {name: words["hangar.locked"] if level is None else words[f"hangar.{name}"] for name in SCENE_PAGES}
    return {
        "tokens": tokens.payload(),
        "engine": {"name": current_engine.name(), "thrust": current_engine.thrust_text(level)},
        "labels": labels,
        "locked": level is None,
        "words": {"alt": words["hangar.alt"], "loading": words["hangar.loading"], "still": words["hangar.still"]},
    }


def render_scene(pages, level):
    """Draw the hangar, and the same two doors as ordinary links."""
    words = content.sections("levels")
    tc_component.show("hangar", scene_payload(level), "hangar", on_scene_event)
    if level is None:
        return
    with st.container(key="kb_doors"):
        for name, key in SCENE_PAGES.items():
            st.page_link(pages[key], label=words[f"hangar.{name}"], icon=levels.PAGES[key].icon)


def _logo():
    st.markdown(f'<img class="kb-logo" src="{style.brand_url("logo_small.png")}" alt="K.B. Aerospace Corporation">',
                unsafe_allow_html=True)


def render_picker():
    """Draw the first visit's menu: the title and one card per level."""
    words = content.sections("levels")
    _logo()
    st.title(words["picker.title"])
    st.caption(words["picker.caption"])
    st.write(words["picker.intro"])
    for level in levels.LEVEL_KEYS:
        name = words[f"{level}.name"]
        with st.container(key=f"kb_level_card_{level}"):
            st.subheader(name)
            st.markdown(f"**{words[f'{level}.tagline']}** {words[f'{level}.audience']}")
            st.button(f"Start as {name}", key=f"pick_{level}", type="primary", on_click=levels.pick, args=(level,),
                      **theme.button_icon(levels.LEVEL_ICONS[level]), **theme.stretch_button())


def render_menu(pages, level):
    """Draw a level's menu beside the scene: its pages in groups."""
    words = content.sections("levels")
    home = content.sections("home", level)
    _logo()
    st.title(home["title"])
    if "caption" in home:
        st.caption(home["caption"])
    with st.container(key="kb_menu"):
        for heading, roles in GROUPS:
            keys = [key for key in levels.LEVEL_PAGES[level] if levels.PAGES[key].role in roles]
            if not keys:
                continue
            st.markdown(f'<div class="kb-group">{words[heading]}</div>', unsafe_allow_html=True)
            for key in keys:
                st.page_link(pages[key], label=menu_label(key, level), icon=pages[key].icon)
            if heading == "menu.missions":
                st.page_link(pages["test_flight"], label=words["menu.flight_missions"], icon=pages["test_flight"].icon)


def _cards(level):
    """Return the home page's cards at a level as (page key, title, text)."""
    words = content.sections("home", level)
    if level == levels.ENGINEER:
        return [(key, levels.PAGES[key].title, words[f"card.{key}"]) for key in levels.ENGINEER_MENU_CARDS]
    return [(key, words[f"card.{key}.title"], content.render(words[f"card.{key}.text"], level))
            for key in levels.LEVEL_PAGES[level] if key != "home"]


def render_overview(pages, level):
    """Draw what is below the scene: the introduction and a card per page."""
    from ui import shell  # here, because the shell's top bar uses menu_label()

    words = content.sections("home", level)
    current_engine.render_note(level, "home")
    st.markdown(content.render(words["intro"], level), unsafe_allow_html=True)
    cards = _cards(level)
    for start in range(0, len(cards), CARDS_PER_ROW):
        for column, (key, title, text) in zip(st.columns(CARDS_PER_ROW), cards[start:start + CARDS_PER_ROW]):
            with column:
                shell.card(key, title, text, pages[key], icon=pages[key].icon)
    last = "footer" if level == levels.ENGINEER else "more"
    if words.get(last):
        st.caption(content.render(words[last], level), unsafe_allow_html=True)


def menu_label(page_key, level):
    """Return how a level's menus name a page."""
    if page_key == "home":
        return "Hangar"
    if level in (levels.EXPLORER, levels.PILOT):
        words = content.sections("home", level)
        return words.get(f"card.{page_key}.title", levels.PAGES[page_key].title)
    return levels.PAGES[page_key].title


def render(pages):
    """Draw the home page for the current level (the level cards when none is chosen)."""
    level = levels.current()
    scene, menu = st.columns(SCENE_SHARES, gap="medium")
    with scene:
        render_scene(pages, level)
    with menu:
        if level is None:
            render_picker()
        else:
            render_menu(pages, level)
    if level is not None:
        render_overview(pages, level)
