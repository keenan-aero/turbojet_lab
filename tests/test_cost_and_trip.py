"""Operating cost and CO2 at three depths, Fuel for the Trip and badges (SPEC 14.3, 14.7.1, 14.8, 14.9)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from game import explorer_missions as em
from game.missions import steady_point
from realworld import data, models
from thermo import EngineInputs
from ui import cost_view, units
from ui.state import INPUT_DEFAULTS

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = 120  # s
DESIGN = EngineInputs(**INPUT_DEFAULTS)
PRICE = units.default_fuel_price()


# --- Cost -----------------------------------------------------------------------------------------------


def test_cost_per_unit_thrust_is_tsfc_times_the_fuel_price():
    result = steady_point(DESIGN, 100)
    per_hour = units.fuel_cost_per_hour(result.m_dot_f, PRICE)
    per_kN = cost_view.cost_per_kN_hour(result.performance.tsfc_kg_per_N_h, PRICE)
    assert per_kN == pytest.approx(per_hour / (result.performance.thrust / 1000.0), rel=1e-9)
    assert cost_view.price_per_kg(PRICE) == pytest.approx(
        PRICE / (data.value("us_gallon") * data.value("jet_a_density") / 1000.0))


def test_engineer_cost_section_shows_the_numbers():
    def script():
        from game.missions import steady_point
        from thermo import EngineInputs
        from ui import cost_view, state
        from ui.state import INPUT_DEFAULTS

        state.initialize()
        cost_view.render_engineer_costs(steady_point(EngineInputs(**INPUT_DEFAULTS), 100))

    app = AppTest.from_function(script, default_timeout=TIMEOUT).run()
    assert not app.exception
    labels = [item.label for item in app.metric]
    assert {"Fuel cost", "Cost per kN of thrust", "CO\u2082"} <= set(labels)
    result = steady_point(DESIGN, 100)
    shown_price = round(PRICE, 2)  # the price input holds cents
    expected = f"US$ {units.fuel_cost_per_hour(result.m_dot_f, shown_price):,.0f}/h"
    assert next(item.value for item in app.metric if item.label == "Fuel cost") == expected


# --- Fuel for the Trip ------------------------------------------------------------------------------------


def test_trip_needs_come_from_the_sourced_rules():
    weight = models.ILLUSTRATIVE_JET_MASS * data.value("standard_gravity")
    assert models.cruise_thrust_required() == pytest.approx(weight / data.value("airliner_lift_to_drag"))
    leg = em.trip_leg(DESIGN, "takeoff", 80)
    assert leg.needed == pytest.approx(models.takeoff_thrust_required() / 1000.0)
    cruise = em.trip_leg(DESIGN, "cruise", 75)
    point = steady_point(em.trip_conditions(DESIGN, "cruise"), 75)
    assert cruise.fuel == pytest.approx(point.m_dot_f * models.TRIP_SECONDS["cruise"])


def test_trip_is_achievable_and_not_passed_by_default():
    legs, left, arrived = em.plan_trip(DESIGN, {"takeoff": 80, "cruise": 75, "landing": 0})
    assert arrived and em.trip_stars(left) == 3
    assert not em.plan_trip(DESIGN, {"takeoff": 0, "cruise": 0, "landing": 0})[2]  # idle cannot take off
    assert not em.plan_trip(DESIGN, {"takeoff": 100, "cruise": 100, "landing": 100})[2]  # full power runs dry
    assert not em.plan_trip(DESIGN, {"takeoff": 80, "cruise": 70, "landing": 0})[2]  # too little to hold altitude


def test_trip_stars():
    tank = models.TRIP_TANK
    assert [em.trip_stars(share * tank) for share in (0.2, 0.07, 0.01, 0.0)] == [3, 2, 1, 0]


def open_missions(level, page):
    app = AppTest.from_file(APP, default_timeout=TIMEOUT)
    app.query_params["level"] = level
    app.switch_page(page).run()
    assert not app.exception, [error.message for error in app.exception]
    return app


def test_fuel_for_the_trip_through_the_app_and_its_badge():
    from ui import badges, explorer_missions, level_missions

    app = open_missions("explorer", "ui/pages/explorer_missions.py")
    app.button(key="explorer_start_fuel_trip").click().run()
    for power in (80, 75, 0):
        app.slider(key=explorer_missions.TRIP_LEVER).set_value(power).run()
        app.button(key="trip_fly").click().run()
        assert not app.exception
    assert any("You made it" in item.value for item in app.success)
    assert app.session_state[level_missions.PROGRESS_KEY]["explorer"]["fuel_trip"]["stars"] == 3
    assert "fuel_expert" in app.session_state[badges.BADGES_KEY]


def test_running_dry_is_explained():
    from ui import explorer_missions

    app = open_missions("explorer", "ui/pages/explorer_missions.py")
    app.button(key="explorer_start_fuel_trip").click().run()
    for power in (100, 100):
        app.slider(key=explorer_missions.TRIP_LEVER).set_value(power).run()
        app.button(key="trip_fly").click().run()
    assert any("ran dry" in item.value for item in app.warning)


# --- Explorer counter and badges -------------------------------------------------------------------------


def test_explorer_counter_numbers():
    result = steady_point(DESIGN, 100)
    co2 = units.co2_kg_per_hour(result.m_dot_f)
    assert co2 == pytest.approx(result.m_dot_f * 3600.0 * data.value("co2_per_kg_fuel"))
    assert co2 / data.value("car_mass") > 1.0  # an hour at full power makes several cars' weight of CO2


def test_badges_show_on_the_explorer_mission_screen():
    from ui import badges

    app = open_missions("explorer", "ui/pages/explorer_missions.py")
    assert any("none yet" in item.value for item in app.markdown)
    app.session_state[badges.BADGES_KEY] = {"engine_builder", "fuel_expert"}
    app.run()
    assert any("Engine Builder" in item.value and "Fuel Expert" in item.value for item in app.markdown)
