"""Test Flight page (SPEC 17.6): what Python sends to the 3D view, and the page at every level.

The 3D view itself is checked in a real browser by test_browser_flight_page.py.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from realworld import aircraft, budget
from thermo import EngineInputs
from thermo.constants import SPOOL_TAU_DEFAULT
from ui import budget_view, content, explorer_missions, flight, flight_engines, level_missions, levels, units
from ui.operating import inputs_to_dict
from ui.state import INPUT_DEFAULTS, SAVED_CASES_KEY

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "ui" / "frontend"
VENDORED = {  # three 0.170.0 from the npm registry, checked against the registry's integrity hash on 2026-12-19
    "three.module.min.js": "08fd7545d13d2c7fb65ab691530a802dafefd638596501854f267d0fb13c39e7",
    "LICENSE": "4c40a1ef62450b857c3b2aaf294936304cd552d965fbcd9d32d4c5bcf4ba4454",
}
DESIGN = EngineInputs(**INPUT_DEFAULTS)
TIMEOUT = 60  # s


def payload(level, engines=1, fuel=2500.0, design=DESIGN, **more):
    return flight.flight_payload(design, SPOOL_TAU_DEFAULT, engines, fuel, level, **more)


def open_page(level, **state):
    """Open Test Flight in AppTest with some session state; skip where AppTest cannot switch pages."""
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT)
    app.query_params["level"] = level
    for key, value in state.items():
        app.session_state[key] = value
    app.switch_page("ui/pages/test_flight.py").run()
    assert not app.exception
    if flight.words(level)["title"] not in [item.value for item in app.title]:
        pytest.skip("this Streamlit version's AppTest cannot switch st.navigation pages (the app itself is unaffected)")
    return app


def sent(app):
    """Return the payload the page sent to the 3D view."""
    arguments = json.loads(app.get("component_instance")[0].proto.json_args)
    assert arguments["kind"] == "flight"
    return json.loads(arguments["payload"])


def test_the_quality_control_gives_up_shadow_and_reflections_before_pixels():
    source = (FRONTEND / "flight.js").read_text(encoding="utf-8")
    steps = re.findall(r"ratio: ([\d.]+), shadows: (\w+), reflections: (\w+)", source)
    assert steps[:3] == [("2", "true", "true"), ("2", "false", "true"), ("2", "false", "false")]
    ratios = [float(ratio) for ratio, _, _ in steps]
    assert ratios == sorted(ratios, reverse=True) and ratios[-1] < 1.0


@pytest.mark.parametrize("name", VENDORED)
def test_three_js_is_the_pinned_release(name):
    data = (FRONTEND / "vendor" / "three" / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == VENDORED[name]


def test_nothing_is_loaded_from_another_site():
    for name in ("flight.js", "flight_world.js", "flight_physics.js", "flight_hud.js", "host.js"):
        assert not re.search(r"https?://(?!www\.w3\.org)", (FRONTEND / name).read_text(encoding="utf-8")), name


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_the_payload_has_every_word_and_field_the_3d_view_uses(level):
    data = json.loads(json.dumps(payload(level), allow_nan=False))
    script = "".join((FRONTEND / name).read_text(encoding="utf-8") for name in ("flight.js", "flight_hud.js"))
    used = set(re.findall(r"\b(?:W|P\.words)\.([a-z_A-Z]+)", script))
    used |= {f"{card}.{part}" for card in ("start", "paused", "crashed", "reached", "ended") for part in ("title", "text", "button")}
    assert used <= set(data["words"]), used - set(data["words"])
    assert set(re.findall(r"\bP\.([a-z_]+)", script)) <= set(data)
    assert "{n}" in data["words"]["warp"] and "{fps}" in data["words"]["fps"]
    assert all(len(row) == 2 and all(row) for row in data["keys"] + data["touch"])
    cells = data["hud"] + [cell["sub"] for cell in data["hud"] if cell["sub"]]
    assert all(cell["label"] for cell in cells)
    shown = {cell["key"] for cell in cells}
    assert {"V", "h", "climb", "heading", "throttle", "thrust", "T4", "fuel", "fuel_flow"} <= shown
    assert ({"tsfc", "T3"} <= shown) == (level == levels.ENGINEER) == bool(data["diagram"])


def test_only_explorer_levels_the_wings_by_itself():
    assert [payload(level)["auto_level"] for level in levels.LEVEL_KEYS] == [level == levels.EXPLORER for level in levels.LEVEL_KEYS]


def test_a_flight_restarts_only_when_the_engine_the_load_or_the_level_changes():
    first = payload(levels.PILOT)["id"]
    assert payload(levels.PILOT)["id"] == first
    others = [payload(levels.PILOT, engines=2), payload(levels.PILOT, fuel=1000.0), payload(levels.ENGINEER),
              payload(levels.PILOT, design=EngineInputs(**{**INPUT_DEFAULTS, "r_p": INPUT_DEFAULTS["r_p"] + 2}))]
    assert len({first, *(item["id"] for item in others)}) == 5


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_the_limiter_message_says_it_is_the_model(level):
    text = payload(level)["words"]["limiter"].lower()
    assert "model" in text
    assert level == levels.EXPLORER or ("0.85" in text and "limit" in text)


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_the_page_runs_shows_the_specs_and_states_its_limits(level):
    app = open_page(level)
    words = flight.words(level)
    text = " ".join(item.value for item in app.markdown)
    assert content.render(words["limits"], level) in text
    assert ("Anderson" in text) == (level == levels.ENGINEER)
    assert len(app.metric) == 4
    thrust = flight.engine_table(DESIGN, SPOOL_TAU_DEFAULT).static_thrust
    expected = thrust / units.weight_N("car_mass") if level == levels.EXPLORER else thrust / 1000.0
    assert float(app.metric[0].value.split()[0]) == pytest.approx(expected, abs=0.051)
    assert any(str(round(DESIGN.eta_c * 100)) in item.value for item in app.caption)
    first = sent(app)
    assert first["fuel"] == pytest.approx(aircraft.JET.fuel_max / 2)
    app.radio(key="flight_engines").set_value(2).run()
    assert not app.exception
    assert sent(app)["flight"]["engines"] == 2 and sent(app)["id"] != first["id"]


# --- The engine picker (SPEC 17.3) -----------------------------------------------------------------------


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_each_level_is_offered_its_own_engines(level):
    app = open_page(level)
    words = flight.words(level)
    offered = list(app.radio(key=flight_engines.SOURCE_KEY).options)
    # No case is saved and nothing is built yet, so those are explained instead of offered
    expected = [words[f"engine.{name}"] for name in flight_engines.SOURCES[level] if name not in ("built", "saved")]
    assert offered == expected
    missing = [name for name in flight_engines.SOURCES[level] if name in ("built", "saved")]
    captions = [item.value for item in app.caption]
    assert all(words[f"engine.{name}.missing"] in captions for name in missing)


def test_explorer_flies_the_engine_they_built():
    built = {"attempts": 1, "stars": 3, "best": None, "passed": True, "levels": {1: 3}}
    app = open_page(levels.EXPLORER, **{level_missions.PROGRESS_KEY: {"explorer": {"build_engine": built}}})
    app.radio(key=flight_engines.SOURCE_KEY).set_value("built").run()
    app.button(key="flight_install").click().run()
    assert app.session_state[flight_engines.SOURCE_KEY] == "built"
    assert sent(app)["flight"]["engine"]["T4_max"] == DESIGN.T4


def test_explorer_flies_the_parts_picked_in_the_mission():
    app = open_page(levels.EXPLORER, **{explorer_missions.PICK: {"choice": "cast_uncooled", "outcome": None, "passed": None}})
    app.radio(key=flight_engines.SOURCE_KEY).set_value("parts").run()
    assert sent(app)["flight"]["engine"]["T4_max"] == DESIGN.T4  # nothing changes before it is installed
    app.button(key="flight_install").click().run()
    assert not app.exception
    expected = budget.design_for(DESIGN, {"blades": "cast_uncooled", "quality": "standard", "stages": "6"})
    assert sent(app)["flight"]["engine"]["T4_max"] == expected.T4


@pytest.mark.parametrize("level", [levels.PILOT, levels.ENGINEER])
def test_a_budget_design_starts_from_the_last_one_set(level):
    last = {"blades": "single_crystal_tbc", "quality": "advanced", "stages": "4"}
    app = open_page(level, **{budget_view.LAST + level: last})
    app.radio(key=flight_engines.SOURCE_KEY).set_value("budget").run()
    app.button(key="flight_install").click().run()
    assert not app.exception
    table = flight.engine_table(budget.design_for(DESIGN, last), SPOOL_TAU_DEFAULT)
    assert sent(app)["flight"]["engine"]["static_thrust"] == pytest.approx(table.static_thrust)


def test_engineer_flies_the_free_play_setup_and_a_saved_case():
    case = {"label": "Small", "inputs": inputs_to_dict(EngineInputs(**{**INPUT_DEFAULTS, "m_dot_a": 30.0})), "throttle": 70}
    app = open_page(levels.ENGINEER, ctl_T4=1700.0, ctl_tau=3.0, **{SAVED_CASES_KEY: [case]})  # the Free Play setup is the current engine
    assert not app.exception
    engine = sent(app)["flight"]["engine"]
    assert (engine["T4_max"], engine["tau"]) == (1700.0, 3.0)
    assert any("hotter than its blade limit" in item.value for item in app.warning)
    app.radio(key=flight_engines.SOURCE_KEY).set_value("saved").run()
    app.button(key="flight_install").click().run()
    assert sent(app)["flight"]["engine"]["m_dot_design"] == 30.0


# --- "Can't take off" is a result (SPEC 17.5) ----------------------------------------------------------------


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
@pytest.mark.parametrize("changes, engines, verdict", [
    ({"m_dot_a": 18.0}, 1, "long"), ({"m_dot_a": 8.0}, 1, "stuck"), ({"r_p": 40.0, "T4": 1000.0}, 2, "no_thrust")])
def test_an_aircraft_that_cannot_take_off_says_why(level, changes, engines, verdict):
    design = EngineInputs(**{**INPUT_DEFAULTS, **changes})
    fuel = aircraft.JET.fuel_max / 2
    check = flight.takeoff(design, SPOOL_TAU_DEFAULT, engines, fuel)
    assert check.verdict == verdict and not check.possible
    words = flight.words(level)
    table = flight.engine_table(design, SPOOL_TAU_DEFAULT)
    kind, text = flight_engines.takeoff_text(check, table, engines, fuel, words)
    assert kind == "fails" and "{" not in text
    fixes = flight_engines.remedies(table, engines, fuel)
    assert all(words[f"remedy.{name}"] in text for name in fixes or ["none"])
    assert payload(level, engines, fuel, design, notice=text)["notice"] == text


def test_the_page_warns_about_an_engine_that_is_too_weak():
    app = open_page(levels.ENGINEER, ctl_m_dot_a=18.0)
    assert not app.exception
    assert len(app.error) == 1 and "can't take off" in app.error[0].value
    assert sent(app)["notice"] == app.error[0].value
