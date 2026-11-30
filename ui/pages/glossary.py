"""Glossary (SPEC 14.2): every term with the current level's definition.

One shared glossary (content/glossary.yaml) holds three definitions per term. This
page lists the current level's definition and puts the other two in an expander.
The same definitions appear as hover or tap tooltips wherever the content files mark
a term.
"""

import streamlit as st

from ui import content, levels

level = levels.current() or levels.ENGINEER
words = content.sections("glossary", level)
st.title(words["title"])
st.write(words["intro"])
query = st.text_input("Find a word", key="glossary_filter", placeholder="for example: turbine").strip().lower()

entries = sorted(content.glossary().items(), key=lambda item: item[1]["term"].lower())
shown = 0
for key, entry in entries:
    names = [entry["term"], entry.get("explorer_name", ""), *entry.get("aliases", [])]
    if query and not any(query in name.lower() for name in names if name):
        continue
    shown += 1
    with st.container(border=True):
        heading = entry["term"]
        if level == levels.EXPLORER and entry.get("explorer_name"):
            heading = f"{entry['explorer_name']} ({entry['term']})"
        st.markdown(f"**{heading}**: {entry[level]}")
        with st.expander(words["other_levels"]):
            for other in levels.LEVEL_KEYS:
                if other != level:
                    st.markdown(f"*{content.section('levels', f'{other}.name')}:* {entry[other]}")
if shown == 0:
    st.info("No term matches that search.", icon=":material/search_off:")
