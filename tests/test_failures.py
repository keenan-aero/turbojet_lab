"""Failure modes, the blade-life meter and the Failure Simulator (SPEC 14.7.4, 14.9)."""

import random
from dataclasses import replace
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from game import failures
from game.missions import steady_point
from realworld import blade_life, data
from thermo import EngineInputs
from ui import failure_sim, failure_view
from ui.state import INPUT_DEFAULTS, SIMULATOR

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = 120  # s
DESIGN = EngineInputs(**INPUT_DEFAULTS)


# --- The creep rule -----------------------------------------------------------------------------


def test_creep_rule_is_sourced_and_halves_every_15_K():
    entry = data.DATA["blade_life_halving"]
    assert entry.value == 15.0 and entry.units == "K" and entry.approximate
    assert "aeroenginesafety.tugraz.at" in entry.url
    assert blade_life.life_rate(1650.0, 1650.0) == 1.0
    assert blade_life.life_rate(1665.0, 1650.0) == pytest.approx(2.0)
    assert blade_life.life_rate(1635.0, 1650.0) == pytest.approx(0.5)
    assert blade_life.life_rate(1695.0, 1650.0) == pytest.approx(8.0)  # 45 K: about a factor of 10 (source: ~10)
    assert blade_life.temperature_above_limit(4.0) == pytest.approx(30.0)


def test_life_used_integrates_the_rate():
    assert blade_life.life_used([0.0, 3600.0], [1650.0, 1650.0], 1650.0) == pytest.approx(1.0)
    assert blade_life.life_used([0.0, 1800.0, 3600.0], [1665.0] * 3, 1650.0) == pytest.approx(2.0)


def test_blade_meter_zones_follow_the_spec_7_limits():
    assert failure_view.blade_zone(1400.0, 1650.0) == "ok"
    assert failure_view.blade_zone(1600.0, 1650.0) == "caution"
    assert failure_view.blade_zone(1651.0, 1650.0) == "red"


# --- Injected failures ---------------------------------------------------------------------------------


def controls():
    return {**INPUT_DEFAULTS, "throttle": 80, "tau": 3.0}


def test_bird_strike_damages_the_compressor_and_costs_thrust():
    new, stops = failures.inject("bird_strike", controls())
    assert not stops and new["eta_c"] == failures.BIRD_STRIKE_ETA_C
    before = steady_point(DESIGN, 100)
    after = steady_point(replace(DESIGN, eta_c=new["eta_c"]), 100)
    change = failures.changes(before, after)
    assert change["T3"][1] > change["T3"][0]  # more heating for the same pressure ratio
    assert change["thrust"][1] < change["thrust"][0]
    assert change["tsfc"][1] > change["tsfc"][0]


def test_overtemperature_goes_150_K_over_the_blade_limit():
    new, stops = failures.inject("overtemperature", controls())
    assert not stops and new["T4"] == DESIGN.T_blade_limit + 150.0 and new["throttle"] == 100
    result = steady_point(failures.faulty_design("overtemperature", DESIGN), 100)
    assert any(w.code == "turbine_overtemperature" for w in result.warnings)


@pytest.mark.parametrize("failure", ["flameout", "fuel_starvation"])
def test_flameout_and_starvation_stop_the_engine(failure):
    new, stops = failures.inject(failure, controls())
    assert stops and new == controls()


def test_unknown_failures_are_refused():
    with pytest.raises(ValueError):
        failures.inject("stall", controls())  # explained, never simulated (no compressor map)
    with pytest.raises(ValueError):
        failures.faulty_design("icing", DESIGN)


# --- What Went Wrong? ---------------------------------------------------------------------------------


@pytest.mark.parametrize("seed", range(8))
def test_what_went_wrong_cases_can_be_told_apart_from_the_readings(seed):
    case = failures.new_case(DESIGN, random.Random(seed))
    assert set(case.choices) == set(failures.WHAT_WENT_WRONG)
    assert failures.check(case, case.failure)
    assert not any(failures.check(case, other) for other in failures.WHAT_WENT_WRONG if other != case.failure)
    change = failures.changes(case.healthy, case.faulty)
    moved = {key for key, (a, b) in change.items() if abs(b - a) > 1e-6 * max(abs(a), 1.0)}
    signature = {"bird_strike": "T3", "overtemperature": "T4", "turbine_damage": "P5", "nozzle_damage": "T6"}
    assert signature[case.failure] in moved
    if case.failure == "nozzle_damage":  # only the nozzle exit moves among the stations
        assert {"T3", "T4", "T5", "P5"}.isdisjoint(moved)


def test_each_failure_signature_is_unique():
    healthy = steady_point(DESIGN, 100)
    seen = {}
    for failure in failures.WHAT_WENT_WRONG:
        change = failures.changes(healthy, steady_point(failures.faulty_design(failure, DESIGN), 100))
        seen[failure] = frozenset(key for key, (a, b) in change.items() if abs(b - a) > 1e-6 * max(abs(a), 1.0))
    assert len(set(seen.values())) == len(seen)


# --- Pages ----------------------------------------------------------------------------------------------


def open_page(level, page):
    app = AppTest.from_file(APP, default_timeout=TIMEOUT)
    app.query_params["level"] = level
    app.switch_page(page).run()
    assert not app.exception, [error.message for error in app.exception]
    return app


@pytest.mark.parametrize("level", ["explorer", "pilot", "engineer"])
def test_failure_modes_page_at_every_level(level):
    app = open_page(level, "ui/pages/failure_modes.py")
    titles = [item.value for item in app.title]
    if not titles:
        pytest.skip("this Streamlit version's AppTest cannot switch st.navigation pages")
    expected = len(failure_view.MODES[level])
    assert len(app.subheader) == expected
    text = " ".join(item.value for item in app.markdown)
    if level == "engineer":
        assert "Explained only" in text and "compressor map" in text  # stall is never simulated
        assert "TU Graz" in text


def simulator(level):
    def script(level):
        from ui import failure_sim, state

        state.initialize()
        failure_sim.render(level)

    return AppTest.from_function(script, default_timeout=TIMEOUT, kwargs={"level": level}).run()


@pytest.mark.parametrize("level", ["pilot", "engineer"])
def test_simulator_bird_strike_then_repair(level):
    app = simulator(level)
    assert not app.exception
    assert app.button(key="sim_inject").disabled  # the engine must be running
    app.button(key="btn_start").click().run()
    app.radio(key=failure_sim.PICK_KEY).set_value("bird_strike").run()
    app.button(key="sim_inject").click().run()
    assert not app.exception
    assert app.session_state[failure_sim.STATE_KEY]["failure"] == "bird_strike"
    text = " ".join(item.value for item in app.markdown)
    assert "bird" in text.lower() and "kN" in text
    thrust = next(item for item in app.metric if item.label == "Thrust")
    assert thrust.delta.startswith("-")
    app.button(key="sim_repair").click().run()
    assert app.session_state[failure_sim.STATE_KEY] is None


def test_simulator_overtemperature_shows_the_warning_and_the_life_meter():
    app = simulator("engineer")
    app.button(key="btn_start").click().run()
    app.radio(key=failure_sim.PICK_KEY).set_value("overtemperature").run()
    app.button(key="sim_inject").click().run()
    assert not app.exception
    assert any("Turbine overtemperature" in item.value for item in app.error)
    text = " ".join(item.value for item in app.markdown)
    assert "1,024" in text  # 150 K over the limit: 2^(150/15)
    assert app.session_state[SIMULATOR.control_key("throttle")] == 100


@pytest.mark.parametrize("failure", ["flameout", "fuel_starvation"])
def test_simulator_flameout_stops_the_engine(failure):
    app = simulator("pilot")
    app.button(key="btn_start").click().run()
    app.radio(key=failure_sim.PICK_KEY).set_value(failure).run()
    app.button(key="sim_inject").click().run()
    assert not app.exception
    assert not app.session_state[SIMULATOR.running_key]
    assert "zero" in " ".join(item.value for item in app.markdown)


def test_simulator_never_changes_free_play():
    from ui.state import FREE_PLAY

    app = simulator("engineer")
    app.button(key="btn_start").click().run()
    app.radio(key=failure_sim.PICK_KEY).set_value("overtemperature").run()
    app.button(key="sim_inject").click().run()
    assert app.session_state[FREE_PLAY.control_key("T4")] == INPUT_DEFAULTS["T4"]
    assert not app.session_state[FREE_PLAY.running_key]
