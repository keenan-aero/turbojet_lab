"""Mission-select screens and progress for the Explorer and Pilot levels (SPEC 15.5).

Each level has its own missions and its own progress, kept in session state for the
browser session (no accounts): attempts, stars (Explorer) or best score (Pilot), and
whether the mission is done. The missions themselves are drawn by
ui/explorer_missions.py and ui/pilot_missions.py; the Engineer missions stay on the
original Missions page (ui/mission_view.py).
"""

import streamlit as st

from ui import content, guide, theme

PROGRESS_KEY = "tc_level_progress"  # {level: {mission: {"attempts", "stars", "best", "passed", "levels"}}}
ACTIVE_KEY = "tc_level_mission"  # {level: mission key being played, or None}
STAR = "\u2605"
EMPTY_STAR = "\u2606"
MAX_STARS = 3
CARDS_PER_ROW = 3


def _store():
    return st.session_state.setdefault(PROGRESS_KEY, {})


def progress(level, key):
    """Return a mission's progress dict (created on first use)."""
    return _store().setdefault(level, {}).setdefault(
        key, {"attempts": 0, "stars": 0, "best": None, "passed": False, "levels": {}})


def record(level, key, passed, stars=0, score=None, sublevel=None):
    """Record an attempt: count it, keep the best stars and score, and mark the mission done once passed.

    sublevel: Build the Engine's level (1-3), whose best stars are kept separately.
    """
    entry = progress(level, key)
    entry["attempts"] += 1
    entry["passed"] = entry["passed"] or passed
    if passed:
        entry["stars"] = max(entry["stars"], stars)
        if sublevel is not None:
            entry["levels"][sublevel] = max(entry["levels"].get(sublevel, 0), stars)
    if score is not None:
        entry["best"] = score if entry["best"] is None else max(entry["best"], score)


def stars_text(count):
    """Return three stars, `count` of them filled."""
    return STAR * count + EMPTY_STAR * (MAX_STARS - count)


def active(level):
    """Return the mission being played at a level, or None (the select screen)."""
    return st.session_state.setdefault(ACTIVE_KEY, {}).get(level)


def start(level, key, set_up=None):
    """Button callback: open a mission (set_up() prepares its state)."""
    st.session_state.setdefault(ACTIVE_KEY, {})[level] = key
    if set_up is not None:
        set_up()


def leave(level, tear_down=None):
    """Button callback: back to the mission-select screen."""
    st.session_state.setdefault(ACTIVE_KEY, {})[level] = None
    if tear_down is not None:
        tear_down()


def completed(level, keys):
    """Return how many of a level's missions are done."""
    return sum(1 for key in keys if progress(level, key)["passed"])


def render_select(level, missions, set_ups):
    """Draw a level's mission-select screen with each mission's completion status.

    Inputs:
        level: "explorer" or "pilot".
        missions: mission keys in order.
        set_ups: {key: function} preparing each mission when it starts.
    """
    words = content.sections("missions", level)
    st.title(words["page.title"])
    if level == "explorer":
        guide.say(content.render(words["page.guide"], level))
    st.markdown(content.render(words["page.intro"], level), unsafe_allow_html=True)
    done = completed(level, missions)
    st.progress(done / len(missions), text=content.fill(words["page.progress"], {"done": done, "total": len(missions)}))
    if level == "explorer":
        from ui import badges

        earned = [words[f"badge.{key}"] for key in badges.ORDER if key in badges.earned()]
        st.markdown(f"**{words['badge.title']}** " + (", ".join(earned) if earned else words["badge.none"]))
    for first in range(0, len(missions), CARDS_PER_ROW):
        row = missions[first:first + CARDS_PER_ROW]
        for column, key in zip(st.columns(CARDS_PER_ROW), row):
            entry = progress(level, key)
            with column.container(border=True):
                st.subheader(words[f"{key}.title"])
                st.markdown(content.render(words[f"{key}.tagline"], level), unsafe_allow_html=True)
                if level == "explorer":
                    if entry["passed"]:
                        st.markdown(f"**{content.fill(words['status.stars'], {'stars': stars_text(entry['stars'])})}**")
                    else:
                        st.caption(words["status.new"])
                elif entry["passed"]:
                    st.success(content.fill(words["status.passed"], {"best": f"{entry['best']:.0f}"}),
                               icon=":material/task_alt:")
                elif entry["attempts"] and entry["best"] is not None:
                    st.warning(content.fill(words["status.tried"], {"best": f"{entry['best']:.0f}"}),
                               icon=":material/pending:")
                else:
                    st.caption(words["status.new"])
                label = words["button.again"] if entry["attempts"] else words["button.play"]
                st.button(label, key=f"{level}_start_{key}", type="primary", on_click=start,
                          args=(level, key, set_ups.get(key)), **theme.button_icon(":material/flag:"))
    from ui import flight_missions  # here, because that module reads this one's progress

    flight_missions.render_cards(level)


def back_button(level, tear_down=None):
    """Draw the "Back to missions" button."""
    words = content.sections("missions", level)
    st.button(words["button.back"], key=f"{level}_mission_back", on_click=leave, args=(level, tear_down),
              **theme.button_icon(":material/arrow_back:"))
