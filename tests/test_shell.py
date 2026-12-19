"""The app shell, the hangar home screen and the one current engine (SPEC 18.3 to 18.5)."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from thermo import EngineInputs
from thermo.constants import T_BLADE_CAUTION_MARGIN
from ui import content, current_engine, home, levels, shell
from ui.state import FREE_PLAY

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 60  # s
PAGES = [(level, key) for level in levels.LEVEL_KEYS for key in levels.LEVEL_PAGES[level]]
WORDS = content.sections("levels")


def open_page(level=None, page="home", **controls):
    """Run the app on a page of a level; controls: Free Play values set before the first run."""
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT)
    if level is not None:
        app.query_params["level"] = level
    for name, value in controls.items():
        app.session_state[FREE_PLAY.control_key(name)] = value
    path = levels.PAGES[page].path
    if path is not None:
        app.switch_page(path)
    app.run()
    assert not app.exception
    return app


def markdown(app):
    return " ".join(item.value for item in app.markdown)


def sent(app, kind):
    """Return the payload of the first browser component of a kind."""
    for item in app.get("component_instance"):
        arguments = json.loads(item.proto.json_args)
        if arguments.get("kind") == kind:
            return json.loads(arguments["payload"])
    raise AssertionError(f"no {kind} on the page")


# --- The shell ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("level, page", PAGES, ids=[f"{level}-{page}" for level, page in PAGES])
def test_every_page_has_the_bar_the_engine_and_the_footer(level, page):
    app = open_page(level, page)
    text = markdown(app)
    assert shell.FOOTER in text
    assert "**Standard engine**" in text  # under the engine chip
    assert app.radio(key=levels.WIDGET_KEY).value == level


def test_the_footer_names_the_students_and_no_institution_mark():
    assert shell.FOOTER == "K.B. Aerospace is a student project by Keenan Smith and Brandon Avelar."


def test_the_splash_shows_once():
    app = open_page(levels.PILOT)
    assert "kb-splash" in markdown(app)
    app.run()
    assert "kb-splash" not in markdown(app).replace(".kb-splash", "")


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_every_page_of_a_level_is_in_its_navigation(level):
    bar, more = shell.split_pages(level)
    assert sorted(bar + more) == sorted(levels.LEVEL_PAGES[level])
    in_menu = {key for key in levels.LEVEL_PAGES[level] for _, roles in home.GROUPS if levels.PAGES[key].role in roles}
    assert in_menu | {"home", *home.SCENE_PAGES.values()} == set(levels.LEVEL_PAGES[level])


# --- The hangar -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_the_stand_shows_the_current_engine(level):
    app = open_page(level)
    scene = sent(app, "hangar")
    assert scene["engine"]["name"] == "Standard engine" and not scene["locked"]
    assert scene["labels"] == {name: WORDS[f"hangar.{name}"] for name in home.SCENE_PAGES}


def test_the_first_visit_locks_the_scene_and_offers_the_levels():
    app = open_page()
    assert sent(app, "hangar")["locked"]
    app.button(key="pick_pilot").click().run()
    assert not app.exception
    assert not sent(app, "hangar")["locked"]


@pytest.mark.parametrize("target, page", home.SCENE_PAGES.items())
def test_a_click_in_the_scene_asks_for_its_page(target, page, monkeypatch):
    asked = []
    monkeypatch.setattr(home, "go", asked.append)
    monkeypatch.setattr(levels, "current", lambda: levels.PILOT)
    home.on_scene_event({"event": "open", "target": target})
    home.on_scene_event({"event": "open", "target": "elsewhere"})
    assert asked == [page]
    monkeypatch.setattr(levels, "current", lambda: None)
    home.on_scene_event({"event": "open", "target": target})
    assert asked == [page]


# --- The current engine --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_a_changed_engine_reaches_every_place_that_shows_it(level):
    changed = {"r_p": 20.0, "T4": 1600.0, "m_dot_a": 60.0}
    expected = replace(EngineInputs(), **changed)
    thrust = current_engine.static_point(expected)[0]
    scene = sent(open_page(level, **changed), "hangar")["engine"]
    assert "changed" in scene["name"]
    shown = f"{thrust / 1000:.1f} kN" if level != levels.EXPLORER else "cars"
    assert shown in scene["thrust"]
    flight = sent(open_page(level, "test_flight", **changed), "flight")["flight"]["engine"]
    assert (flight["T4_max"], flight["m_dot_design"]) == (1600.0, 60.0)
    assert flight["static_thrust"] == pytest.approx(thrust, rel=2e-3)
    part = open_page(level, "part", **changed)
    assert "**Standard engine, changed**" in markdown(part)


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_hidden_flight_conditions_stay_standard(level, monkeypatch):
    """An engine changed at another level keeps its values; a hidden altitude or speed does not follow."""
    tried = {"altitude": 9000.0, "V0": 200.0, "delta_T_amb": 15.0, "r_p": 18.0}
    monkeypatch.setattr(current_engine, "FREE_PLAY",
                        type("Bench", (), {"design_inputs": staticmethod(lambda: replace(EngineInputs(), **tried))}))
    design = current_engine.design(level)
    shown = levels.shown_controls(level)
    assert design.r_p == 18.0
    for field in current_engine.CONDITIONS:
        assert getattr(design, field) == (tried[field] if field in shown else getattr(EngineInputs(), field))


@pytest.mark.parametrize("level", [levels.PILOT, levels.ENGINEER])
def test_a_budget_design_changes_the_engine_only_when_installed(level):
    app = open_page(level, "budget")
    before = app.session_state[FREE_PLAY.control_key("T4")]
    app.button(key="budget_install").click().run()
    assert not app.exception
    now = app.session_state[FREE_PLAY.control_key("T4")], app.session_state[FREE_PLAY.control_key("T_blade_limit")]
    assert before == EngineInputs().T4 and now[0] == now[1] - T_BLADE_CAUTION_MARGIN
    assert app.session_state[current_engine.RECORD].source == "budget"
    assert "**Standard engine**" not in markdown(app)
    app.button(key="kb_use_standard").click().run()
    assert app.session_state[FREE_PLAY.control_key("T4")] == EngineInputs().T4
    assert "**Standard engine**" in markdown(app)


NOTE = "This engine was changed in Engineer mode"


@pytest.mark.parametrize("changes, noted", [
    ({"r_p": 13.0}, False),  # nearly the standard engine
    ({"T4": 1900.0}, True),  # too hot for its blades
    ({"r_p": 40.0, "T4": 1000.0}, True),  # no thrust
    ({"m_dot_a": 10.0}, True)])  # a fifth of the thrust
def test_explorer_is_told_about_a_very_different_engine(changes, noted):
    app = open_page(levels.ENGINEER, "free_play", **changes)
    app.radio(key=levels.WIDGET_KEY).set_value(levels.EXPLORER).run()
    assert not app.exception
    assert (NOTE in markdown(app)) == noted
    buttons = [button for button in app.button if button.label == WORDS["engine.use_standard"] and button.key != "kb_use_standard"]
    assert len(buttons) == int(noted)
    if noted:
        buttons[0].click().run()
        assert not app.exception
        assert NOTE not in markdown(app) and "**Standard engine**" in markdown(app)


def test_the_note_is_only_for_explorer():
    for level in (levels.PILOT, levels.ENGINEER):
        assert NOTE not in markdown(open_page(level, "engine_lab", T4=1900.0))
