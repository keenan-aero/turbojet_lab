"""Budget Engine model, page and missions (SPEC 14.7.3, 14.8 and 14.9)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from game import budget_missions as bm
from realworld import budget
from thermo import EngineInputs
from ui import units
from ui.state import INPUT_DEFAULTS

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = 120  # s
BASE = EngineInputs(**INPUT_DEFAULTS)
PRICE = units.default_fuel_price()


def test_choices_set_the_model_inputs():
    design = budget.design_for(BASE, {"blades": "single_crystal", "quality": "advanced", "stages": "8"})
    assert design.T_blade_limit == 1650.0 and design.T4 == 1600.0  # 50 K under the limit
    assert (design.eta_c, design.eta_t) == (0.90, 0.92)
    assert design.r_p == pytest.approx(1.3 ** 8)


def test_better_technology_costs_more():
    for options in budget.CATEGORIES.values():
        costs = [item.cost for item in options]
        assert costs == sorted(costs) and len(set(costs)) == len(costs)
    assert "illustrative" in budget.LABEL


def test_fuel_cost_matches_the_app_formula():
    assert budget.hourly_fuel_cost(0.9, PRICE) == pytest.approx(units.fuel_cost_per_hour(0.9, PRICE), rel=1e-12)


@pytest.mark.parametrize("level", ["engineer", "pilot", "explorer"])
def test_each_mission_has_exactly_one_solution_and_the_start_fails(level):
    solutions = bm.solutions(level, BASE, PRICE)
    assert len(solutions) == 1  # achievable, and a real choice
    start = bm.evaluate(BASE, bm.start_choices(level), PRICE)
    assert not bm.check(bm.TARGETS[level], start)[0]


def test_the_solutions_are_the_expected_designs():
    assert bm.solutions("engineer", BASE, PRICE) == [{"blades": "single_crystal", "quality": "standard", "stages": "10"}]
    assert bm.solutions("pilot", BASE, PRICE) == [{"blades": "single_crystal", "quality": "standard", "stages": "8"}]
    assert bm.solutions("explorer", BASE, PRICE) == [{"blades": "single_crystal", "quality": "standard", "stages": "6"}]


def test_outcome_numbers_come_from_the_cycle():
    outcome = bm.evaluate(BASE, {"blades": "single_crystal", "quality": "standard", "stages": "10"}, PRICE)
    assert outcome.thrust == pytest.approx(outcome.result.performance.thrust / 1000.0)
    assert outcome.fuel_cost == pytest.approx(units.fuel_cost_per_hour(outcome.result.m_dot_f, PRICE))
    assert outcome.cost == 9.0


def open_page(level, page):
    app = AppTest.from_file(APP, default_timeout=TIMEOUT)
    app.query_params["level"] = level
    app.switch_page(page).run()
    assert not app.exception, [error.message for error in app.exception]
    return app


@pytest.mark.parametrize("level", ["pilot", "engineer"])
def test_budget_page_loads_and_responds(level):
    app = open_page(level, "ui/pages/budget.py")
    if not app.title:
        pytest.skip("this Streamlit version's AppTest cannot switch st.navigation pages")
    before = [item.value for item in app.metric]
    app.radio(key=f"budget_{level}_stages").set_value("4").run()
    assert not app.exception
    assert [item.value for item in app.metric] != before


def test_engineer_budget_mission_passes_with_the_right_design():
    app = open_page("engineer", "ui/pages/missions.py")
    app.button(key="start_budget").click().run()
    app.button(key="budget_check_engineer").click().run()
    assert any("Not yet" in item.value for item in app.warning)
    for category, key in {"blades": "single_crystal", "quality": "standard", "stages": "10"}.items():
        app.radio(key=f"mission_budget_engineer_{category}").set_value(key).run()
    app.button(key="budget_check_engineer").click().run()
    assert not app.exception
    assert any("Mission complete" in item.value for item in app.success)


def test_pilot_budget_mission_records_progress():
    from ui import level_missions

    app = open_page("pilot", "ui/pages/pilot_missions.py")
    app.button(key="pilot_start_budget").click().run()
    app.radio(key="mission_budget_pilot_blades").set_value("single_crystal").run()
    app.radio(key="mission_budget_pilot_stages").set_value("8").run()
    app.button(key="budget_check_pilot").click().run()
    assert app.session_state[level_missions.PROGRESS_KEY]["pilot"]["budget"]["passed"]


def test_explorer_pick_your_parts():
    from ui import level_missions

    app = open_page("explorer", "ui/pages/explorer_missions.py")
    app.button(key="explorer_start_pick_parts").click().run()
    app.button(key="pick_test").click().run()
    assert any("Pick some blades first" in item.value for item in app.info)
    app.button(key="pick_cast_uncooled").click().run()
    app.button(key="pick_test").click().run()
    assert any("It needs 40 kN" in item.value for item in app.info)
    app.button(key="pick_single_crystal_tbc").click().run()
    app.button(key="pick_test").click().run()
    assert any("You only have 9" in item.value for item in app.info)
    app.button(key="pick_single_crystal").click().run()
    app.button(key="pick_test").click().run()
    assert not app.exception
    assert app.session_state[level_missions.PROGRESS_KEY]["explorer"]["pick_parts"]["passed"]


# --- What it takes to build (SPEC 14.7.2) -----------------------------------------------------------------


def test_every_part_page_has_a_build_section_at_every_level():
    from ui import content, parts

    for level in ("explorer", "pilot", "engineer"):
        words = content.sections("part_page", level)
        assert words["build_title"] and words["exploded.label"] and words["subsystems.title"]
        for name in ("bearings", "fuel", "ignition", "starter", "sensors", "fadec"):
            assert words[f"subsystems.{name}"]
        for key in parts.PART_KEYS:
            assert parts.text(key, level)["build"].strip()


def test_build_numbers_come_from_realworld_data():
    from realworld import data
    from ui import part_view

    values = part_view.page_values("combustor", BASE, 100.0, "engineer")
    assert values["nozzle_parts"] == f"{data.value('leap_nozzle_parts'):.0f}"
    assert values["nozzle_lighter"] == "25" and values["nozzle_durable"] == "5"
    assert values["blade_cost"] == f"{100 * data.value('gas_turbine_blade_cost_share'):.0f}"
    assert "industrial" in data.DATA["gas_turbine_blade_cost_share"].label


def test_exploded_view_is_a_flag_of_the_interactive_engine():
    from ui import engine_diagram

    assert engine_diagram.interaction("engineer", exploded=True)["exploded"] is True
    assert engine_diagram.interaction("engineer")["exploded"] is False
    script = (engine_diagram.SCRIPT_DIR / "engine_diagram.js").read_text(encoding="ascii")
    assert "UI.exploded" in script and "EXPLODE_OFFSETS" in script and "explodeShift(names[k])" in script


def test_exploded_toggle_shows_the_subsystems():
    def script():
        from ui import engine_view, state

        state.initialize()
        engine_view.render_exploded_toggle("pilot")
        engine_view.render_subsystems("pilot")

    app = AppTest.from_function(script, default_timeout=TIMEOUT).run()
    assert not any("What else a real engine needs" in item.value for item in app.markdown)
    app.toggle(key="tc_exploded").set_value(True).run()
    assert not app.exception
    assert any("What else a real engine needs" in item.value for item in app.markdown)
    assert any("FADEC" in item.value for item in app.markdown)
