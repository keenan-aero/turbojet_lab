"""Glossary (SPEC 14.2): every term with the current level's definition.

One shared glossary (content/glossary.yaml) holds three definitions per term. This
page lists the current level's definition; a switch adds the other two.
The same definitions appear as hover or tap tooltips wherever the content files mark
a term.
"""

import streamlit as st

from ui import content, layout, levels

level = levels.current() or levels.ENGINEER
words = content.sections("glossary", level)
st.title(words["title"])
st.write(words["intro"])
search, more = st.columns([2, 1], vertical_alignment="bottom")
query = search.text_input("Find a word", key="glossary_filter", placeholder="for example: turbine").strip().lower()
every_level = more.toggle(words["other_levels"], key="glossary_levels")

entries = sorted(content.glossary().items(), key=lambda item: item[1]["term"].lower())
shown = 0
cards = layout.grid("glossary")
for key, entry in entries:
    names = [entry["term"], entry.get("explorer_name", ""), *entry.get("aliases", [])]
    if query and not any(query in name.lower() for name in names if name):
        continue
    shown += 1
    heading = entry["term"]
    if level == levels.EXPLORER and entry.get("explorer_name"):
        heading = f"{entry['explorer_name']} ({entry['term']})"
    text = f"**{heading}**: {entry[level]}"
    if every_level:
        text += "".join(f"\n\n*{content.section('levels', f'{other}.name')}:* {entry[other]}"
                        for other in levels.LEVEL_KEYS if other != level)
    with cards, layout.panel(f"term_{key}"):
        st.markdown(text)
if shown == 0:
    st.info("No term matches that search.", icon=":material/search_off:")
