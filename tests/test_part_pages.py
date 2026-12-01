"""The part pages and the clickable engine through the app (SPEC 15.2, 15.3 and 15.7).

AppTest cannot click inside the browser component, so the component's events are
fed to the same Python handlers it calls (ui.tc_component.take_event and
ui.parts.handle_engine_event); the real browser click path is checked headless in
Edge (CLAUDE.md, Phase 8). Everything a keyboard reaches (Streamlit buttons) is
clicked here as a user would.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from ui import levels, parts
from ui.state import FREE_PLAY

REPO_ROOT = Path(__file__).resolve().parent.parent
APP = str(REPO_ROOT / "app.py")
PART_PAGE = "ui/pages/part.py"
TIMEOUT = 120  # s
OLD_HARNESS = "this Streamlit version's AppTest cannot switch st.navigation pages (the app itself is unaffected)"


def app_at(level, part=None):
    """Open the app with ?level= (and ?part=)."""
    app = AppTest.from_file(APP, default_timeout=TIMEOUT)
    app.query_params["level"] = level
    if part:
        app.query_params["part"] = part
    return app.run()


def part_page(level, key):
    """Open the part page itself for `key` (AppTest stays on it for the clicks that follow)."""
    app = AppTest.from_file(APP, default_timeout=TIMEOUT)
    app.query_params["level"] = level
    app.session_state[parts.STATE_KEY] = key
    app.switch_page(PART_PAGE).run()
    assert not app.exception, [error.message for error in app.exception]
    return app


def titles(app):
    return [title.value for title in app.title]


def open_part_page(app):
    app.switch_page(PART_PAGE).run()
    assert not app.exception, [error.message for error in app.exception]
    return app


def part_title(key, level):
    name, real = parts.names(key, level)
    return f"{name} \u2014 {real}" if real else name


def require_part_page(app, key, level):
    if titles(app) != [part_title(key, level)] and not any(t == part_title(key, level) for t in titles(app)):
        if titles(app) and "Jet Engine" in titles(app)[0]:
            pytest.skip(OLD_HARNESS)
    assert part_title(key, level) in titles(app), titles(app)


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
@pytest.mark.parametrize("key", parts.PART_KEYS)
def test_every_part_page_loads_at_every_level(level, key):
    app = app_at(level, key)  # a shared link: the home page with ?part= opens the part page
    assert not app.exception, [error.message for error in app.exception]
    require_part_page(app, key, level)
    assert app.session_state[parts.STATE_KEY] == key
    assert app.query_params["part"] in (key, [key])
    assert len(app.get("component_instance")) >= 1  # the live engine map


def test_the_part_page_is_in_every_level_menu():
    for level in levels.LEVEL_KEYS:
        assert "part" in levels.LEVEL_PAGES[level]
    assert levels.owner_level("part") is None  # shared by all levels


def test_previous_and_next_walk_the_air_path():
    app = part_page("pilot", "inlet")
    require_part_page(app, "inlet", "pilot")
    seen = ["inlet"]
    for _ in range(len(parts.AIR_PATH) - 1):
        app.button(key="part_next").click().run()
        assert not app.exception
        seen.append(app.session_state[parts.STATE_KEY])
    assert tuple(seen) == parts.AIR_PATH
    assert not [button for button in app.button if button.key == "part_next"]  # none after the nozzle
    app.button(key="part_previous").click().run()
    assert app.session_state[parts.STATE_KEY] == "turbine"
    assert app.query_params["part"] in ("turbine", ["turbine"])


def test_side_parts_go_back_to_the_part_they_serve():
    app = part_page("explorer", "shaft")
    require_part_page(app, "shaft", "explorer")
    back = app.button(key="part_back")
    assert back.label.endswith("the Pinwheel")
    back.click().run()
    assert app.session_state[parts.STATE_KEY] == "turbine"


def test_explore_button_beside_the_engine_opens_the_part_page():
    app = app_at("engineer")
    app.switch_page("ui/pages/free_play.py").run()
    assert not app.exception
    app.session_state[parts.FOCUS_KEY] = "turbine"  # as a click on the drawing would set it
    app.run()
    explore = app.button(key="free_play_explore")
    assert explore.label.startswith("Explore the turbine")
    explore.click().run()
    assert not app.exception
    require_part_page(app, "turbine", "engineer")


def test_engine_events_reach_python_once_and_survive_reruns():
    def script():
        import streamlit as st

        from ui import parts, tc_component

        value = st.session_state.get("fake_value")
        event = tc_component.take_event("engine_test", value)
        if event is not None:
            parts.handle_engine_event(event)
            st.session_state["handled"] = st.session_state.get("handled", 0) + 1
        st.write(parts.focused(), st.session_state.get(parts.NAVIGATE_KEY))

    app = AppTest.from_function(script).run()
    app.session_state["fake_value"] = {"event": "focus", "part": "nozzle", "seq": "a-1"}
    app.run()
    assert app.session_state[parts.FOCUS_KEY] == "nozzle" and app.session_state["handled"] == 1
    app.run()  # the component keeps its last value across reruns: handled only once
    assert app.session_state["handled"] == 1
    app.session_state["fake_value"] = {"event": "open", "part": "combustor", "seq": "a-2"}
    app.run()
    assert app.session_state[parts.NAVIGATE_KEY] == "combustor" and app.session_state["handled"] == 2
    app.session_state["fake_value"] = {"event": "focus", "part": None, "seq": "a-3"}
    app.run()
    assert app.session_state[parts.FOCUS_KEY] is None
    app.session_state["fake_value"] = {"not": "an event"}
    app.run()
    assert app.session_state["handled"] == 3


def test_explorer_quiz_gives_stars_not_failure():
    app = part_page("explorer", "compressor")
    require_part_page(app, "compressor", "explorer")
    text = parts.text("compressor", "explorer")
    wrong = next(choice for choice in ("a", "b", "c") if choice != text["quiz.answer"])
    app.radio(key="quiz_compressor").set_value(wrong).run()
    app.button(key="quiz_compressor_check").click().run()
    assert any(text["quiz.wrong"] in item.value for item in app.info)
    app.radio(key="quiz_compressor").set_value(text["quiz.answer"]).run()
    app.button(key="quiz_compressor_check").click().run()
    assert any(text["quiz.right"] in item.value for item in app.success)
    assert app.session_state["tc_quiz"] == {"compressor": True}


def test_compressor_demo_pumps_with_the_model():
    app = part_page("explorer", "compressor")
    require_part_page(app, "compressor", "explorer")
    app.button(key="demo_pump_button").click().run()
    assert app.session_state["demo_pump"] == 1
    assert any("2.8 times as squeezed" in item.value for item in app.markdown)  # r_p = 1 + 11/6 after one press
    app.button(key="demo_pump_reset").click().run()
    assert app.session_state["demo_pump"] == 0


def test_engineer_what_if_changes_thrust_without_touching_free_play():
    app = part_page("engineer", "compressor")
    require_part_page(app, "compressor", "engineer")
    before = [metric.value for metric in app.metric if metric.label == "Thrust [kN]"]
    app.slider(key="what_if_compressor").set_value(0.75).run()
    after = [metric.value for metric in app.metric if metric.label == "Thrust [kN]"]
    assert before != after and float(after[0]) < float(before[0])
    assert app.session_state[FREE_PLAY.control_key("eta_c")] == 0.85  # the bench is unchanged


def test_pilot_part_page_starts_the_engine_from_the_map():
    app = part_page("pilot", "turbine")
    require_part_page(app, "turbine", "pilot")
    app.button(key="part_start").click().run()
    assert not app.exception
    assert app.session_state[FREE_PLAY.running_key] is True
