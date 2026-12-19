"""Tests for the experience levels (SPEC 14.2 and 14.9): pure helpers and the app through AppTest."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from realworld import data
from thermo import EngineInputs, run_cycle
from thermo.constants import SPOOL_TAU_DEFAULT
from ui import levels, units
from ui.operating import operating_inputs
from ui.state import FREE_PLAY, INPUT_DEFAULTS

REPO_ROOT = Path(__file__).resolve().parent.parent
APP = str(REPO_ROOT / "app.py")
TIMEOUT = 180  # s, the Validation page runs every check on its first visit
CONTROL_KEYS = FREE_PLAY.keys
HOME_TITLES = {"explorer": "Jet Engine Explorer", "pilot": "Jet Engine Flight Deck", "engineer": "Jet Engine Test Cell"}
OLD_HARNESS = "this Streamlit version's AppTest cannot switch st.navigation pages (the app itself is unaffected)"


# --- Pure helpers ----------------------------------------------------------------------------------


def test_the_level_comes_from_the_session_then_the_url():
    assert levels.resolve_level("pilot", "explorer") == "pilot"
    assert levels.resolve_level(None, "explorer") == "explorer"
    assert levels.resolve_level(None, "admin") is None
    assert levels.resolve_level("bogus", None) is None


def test_each_level_has_its_own_menu():
    assert "validation" not in levels.LEVEL_PAGES["explorer"]
    assert "validation" not in levels.LEVEL_PAGES["pilot"]
    assert set(levels.ENGINEER_MENU_CARDS) <= set(levels.LEVEL_PAGES["engineer"])
    for pages in levels.LEVEL_PAGES.values():
        assert pages[0] == "home" and "glossary" in pages
    for spec in levels.PAGES.values():
        assert spec.path is None or (REPO_ROOT / spec.path).is_file(), spec.path


def test_switching_levels_keeps_the_page_role():
    assert levels.counterpart("free_play", "pilot") == "pilot_engine"
    assert levels.counterpart("pilot_engine", "explorer") == "explorer_engine"
    assert levels.counterpart("explorer_engine", "engineer") == "free_play"
    assert levels.counterpart("validation", "explorer") == "home"
    assert levels.counterpart("glossary", "explorer") == "glossary"
    assert levels.owner_level("validation") == "engineer"
    assert levels.owner_level("explorer_engine") == "explorer"
    assert levels.owner_level("glossary") is None


def test_hidden_controls_run_at_their_defaults():
    custom = EngineInputs(altitude=5000.0, V0=100.0, delta_T_amb=10.0, r_p=20.0, T4=1600.0, eta_c=0.7,
                          gas_model="two_gas", m_dot_a=80.0)
    pilot = levels.level_design(custom, "pilot")
    assert (pilot.altitude, pilot.V0, pilot.delta_T_amb, pilot.r_p) == (5000.0, 100.0, 10.0, 20.0)
    assert (pilot.T4, pilot.eta_c, pilot.gas_model, pilot.m_dot_a) == tuple(
        INPUT_DEFAULTS[name] for name in ("T4", "eta_c", "gas_model", "m_dot_a")
    )
    assert levels.level_design(custom, "explorer") == EngineInputs()
    assert levels.level_design(custom, "engineer") == custom
    assert levels.level_tau(4.0, "pilot") == SPOOL_TAU_DEFAULT
    assert levels.level_tau(4.0, "engineer") == 4.0


# --- The app through AppTest -------------------------------------------------------------------------------


def fresh(level=None):
    app = AppTest.from_file(APP, default_timeout=TIMEOUT)
    if level:
        app.query_params["level"] = level
    return app.run()


def open_page(app, path):
    app.switch_page(path).run()
    assert not app.exception, [error.message for error in app.exception]
    if [title.value for title in app.title] in [[title] for title in HOME_TITLES.values()]:
        pytest.skip(OLD_HARNESS)
    return app


def titles(app):
    return [title.value for title in app.title]


def test_the_first_screen_is_the_level_picker():
    app = fresh()
    assert not app.exception
    assert titles(app) == ["Jet Engine Test Cell"]
    assert [subheader.value for subheader in app.subheader] == ["Explorer", "Pilot", "Engineer"]
    assert app.session_state[levels.STATE_KEY] is None


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_picking_a_level_opens_its_home_and_puts_it_in_the_url(level):
    app = fresh()
    app.button(key=f"pick_{level}").click().run()
    assert not app.exception
    assert titles(app) == [HOME_TITLES[level]]
    assert app.query_params["level"] in (level, [level])
    assert app.radio(key=levels.WIDGET_KEY).value == level


def test_a_link_with_the_level_opens_that_level():
    app = fresh("pilot")
    assert titles(app) == [HOME_TITLES["pilot"]]
    assert app.session_state[levels.STATE_KEY] == "pilot"


@pytest.mark.parametrize("level, page", [
    (level, page) for level in levels.LEVEL_KEYS for page in levels.LEVEL_PAGES[level] if page != "home"
])
def test_every_page_of_every_level_loads(level, page):
    app = open_page(fresh(level), levels.PAGES[page].path)
    assert titles(app)
    assert app.session_state[levels.STATE_KEY] == level


def test_switching_levels_mid_run_keeps_the_engine_and_its_settings():
    app = open_page(fresh("engineer"), "ui/pages/free_play.py")
    app.button(key="btn_start").click().run()
    app.slider(key=CONTROL_KEYS["throttle"]).set_value(60).run()
    app.slider(key=CONTROL_KEYS["r_p"]).set_value(20.0).run()
    app.slider(key=CONTROL_KEYS["T4"]).set_value(1600.0).run()

    app.radio(key=levels.WIDGET_KEY).set_value("pilot").run()
    assert not app.exception and titles(app) == ["Fly the Engine"]
    assert app.session_state[FREE_PLAY.running_key]
    assert app.slider(key=CONTROL_KEYS["throttle"]).value == 60
    assert app.slider(key=CONTROL_KEYS["r_p"]).value == 20.0  # Pilot shows the pressure ratio

    app.radio(key=levels.WIDGET_KEY).set_value("explorer").run()
    assert not app.exception and titles(app) == ["Explore the Engine"]
    assert app.session_state[FREE_PLAY.running_key]
    assert app.slider(key=CONTROL_KEYS["throttle"]).value == 60

    app.radio(key=levels.WIDGET_KEY).set_value("engineer").run()
    assert not app.exception and titles(app) == ["Free Play"]
    assert app.slider(key=CONTROL_KEYS["T4"]).value == 1600.0  # the Engineer's own setting came back


def test_switching_from_an_engineer_only_page_goes_home():
    app = open_page(fresh("engineer"), "ui/pages/theory.py")
    app.radio(key=levels.WIDGET_KEY).set_value("explorer").run()
    assert not app.exception and titles(app) == [HOME_TITLES["explorer"]]


def test_explorer_page_shows_comparisons_computed_from_the_model():
    app = open_page(fresh("explorer"), "ui/pages/explorer_engine.py")
    assert any("off" in item.value for item in app.info)
    app.button(key="btn_start").click().run()
    assert not app.exception
    result = run_cycle(operating_inputs(EngineInputs(), 100))
    text = " ".join(item.value for item in app.markdown)
    assert units.thrust_phrase(result.performance.thrust) in text
    assert units.format_temperature(result.stations["4"].T, "explorer") in text
    assert f"{units.fuel_buckets_per_minute(result.m_dot_f):.1f} big buckets" in text


def test_pilot_page_shows_cost_and_co2_from_the_fuel_flow():
    app = open_page(fresh("pilot"), "ui/pages/pilot_engine.py")
    app.button(key="btn_start").click().run()
    assert not app.exception
    result = run_cycle(operating_inputs(EngineInputs(), 100))
    metrics = {item.label: item.value for item in app.metric}
    price = data.value("jet_fuel_price")
    assert metrics["Fuel cost"] == f"US$ {units.fuel_cost_per_hour(result.m_dot_f, round(price, 2)):,.0f}/h"
    assert metrics["CO\u2082"] == f"{units.co2_kg_per_hour(result.m_dot_f):,.0f} kg/h"
    assert metrics["Fuel"] == f"{units.fuel_liters_per_hour(result.m_dot_f):,.0f} L/h"
    app.number_input(key="fuel_price").set_value(5.0).run()
    assert {item.label: item.value for item in app.metric}["Fuel cost"] == (
        f"US$ {units.fuel_cost_per_hour(result.m_dot_f, 5.0):,.0f}/h"
    )
    app.toggle(key="pilot_engineer_view").set_value(True).run()
    assert not app.exception


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_glossary_page_lists_every_term_for_the_level(level):
    from ui import content

    app = open_page(fresh(level), "ui/pages/glossary.py")
    shown = [item.value for item in app.markdown if item.value.startswith("**") and "**: " in item.value]
    assert len(shown) == len(content.glossary())
    assert any(content.glossary()["compressor"][level] in value for value in shown)
    app.text_input(key="glossary_filter").input("turbine").run()
    assert 1 <= len([item for item in app.markdown if item.value.startswith("**") and "**: " in item.value]) < len(content.glossary())
