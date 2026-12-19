"""Test Flight missions (SPEC 17.8): achievable, not passed by doing nothing, and debriefs with true numbers."""

import json
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from analysis import flight_table
from game import flight_missions as missions
from game import flight_pilots as pilots
from realworld import aircraft
from realworld import flight_model as fm
from thermo import EngineInputs, run_cycle
from thermo.constants import SPOOL_TAU_DEFAULT
from ui import content, flight, flight_missions, level_missions, levels
from ui.state import INPUT_DEFAULTS

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = 60  # s
JET = aircraft.JET
DESIGN = EngineInputs(**INPUT_DEFAULTS)
LOADS = (0.2, 0.5, 1.0)  # of full tanks: the choices on the page
ROW = [0.0] * len(missions.LOG_FIELDS)
GAME_DT = fm.DT  # the proofs fly at the game's own time step


def standard(engines=1):
    """The standard engine on the Test Flight aircraft (the table the page uses)."""
    return fm.Flight(JET, flight.engine_table(DESIGN, SPOOL_TAU_DEFAULT), engines)


def fly(mission, pilot, craft, fuel, seconds=3000.0):
    """Fly a mission at the game's time step; return the log as the browser sends it."""
    state, _ = missions.start(mission, fuel)
    log = pilots.record(craft, state, pilot, seconds, lambda now: missions.finished(mission, now), dt=GAME_DT)
    return json.loads(json.dumps(log))


def scripted(mission, craft, fuel):
    """The scripted pilot that should pass a mission."""
    if mission in missions.HEIGHTS:
        return pilots.Climber(craft, 170.0)
    if mission == missions.CRUISE:
        best = missions.best_cruise(craft.table, JET, craft.engines, fuel)
        return pilots.Cruiser(craft, missions.WAYPOINT, best.height, best.speed, dt=GAME_DT)
    return pilots.Lander(craft)


def hands_off(mission, level=False):
    """A pilot who never touches the controls."""
    _, throttle = missions.start(mission, 1.0)
    controls = fm.Controls(throttle=throttle, level=level)
    return lambda state: controls


# --- Achievable, and not for free ----------------------------------------------------------------------------


@pytest.mark.parametrize("share", LOADS)
@pytest.mark.parametrize("mission", missions.LEVEL_MISSIONS["engineer"])
def test_a_scripted_pilot_passes_with_the_standard_engine(mission, share):
    craft, fuel = standard(), share * JET.fuel_max
    log = fly(mission, scripted(mission, craft, fuel), craft, fuel)
    result = missions.judge(mission, craft, log)
    assert result.passed and result.outcome == "reached"
    assert 70.0 <= result.score <= 100.0


@pytest.mark.parametrize("mission", missions.LEVEL_MISSIONS["explorer"])
def test_explorer_missions_can_be_passed_with_auto_leveling(mission):
    craft, fuel = standard(), 0.5 * JET.fuel_max
    pilot = scripted(mission, craft, fuel)
    pilot.controls.level = True
    result = missions.judge(mission, craft, fly(mission, pilot, craft, fuel), simple=True)
    assert result.passed and result.stars >= 2


@pytest.mark.parametrize("share", LOADS)
@pytest.mark.parametrize("level", ["explorer", "engineer"])
@pytest.mark.parametrize("mission", missions.LEVEL_MISSIONS["engineer"])
def test_doing_nothing_does_not_pass(mission, level, share):
    if mission not in missions.LEVEL_MISSIONS[level]:
        return
    craft, simple = standard(), level == "explorer"
    log = fly(mission, hands_off(mission, level=simple), craft, share * JET.fuel_max, seconds=900.0)
    result = missions.judge(mission, craft, log, simple=simple)
    assert not result.passed and result.stars == 0


def test_the_engine_must_stay_within_its_limit():
    hot = EngineInputs(**{**INPUT_DEFAULTS, "T4": 1700.0})
    craft = fm.Flight(JET, flight_table.build_table(hot, 2.0, detail=False), 1)
    result = missions.judge(missions.CLIMB, craft, fly(missions.CLIMB, pilots.Climber(craft, 170.0), craft, 2500.0))
    assert result.outcome == "reached" and not result.passed and "hot" in result.reasons


def test_an_aircraft_too_weak_for_the_mission_gets_a_debrief_not_an_error():
    weak = EngineInputs(**{**INPUT_DEFAULTS, "m_dot_a": 18.0})
    craft = fm.Flight(JET, flight_table.build_table(weak, 2.0, detail=False), 1)
    for mission in (missions.CLIMB, missions.CRUISE):
        log = fly(mission, hands_off(mission), craft, 5000.0, seconds=120.0)
        result = missions.judge(mission, craft, log)
        assert not result.passed
        for level in ("pilot", "engineer"):
            assert all("{" not in text for text in flight_missions.explanation(result, level))


# --- The references -----------------------------------------------------------------------------------------------


def test_the_coarse_reference_time_step_agrees_with_the_games():
    craft, fuel = standard(), 2500.0
    best = missions.best_climb(craft.table, JET, 1, fuel, 3000.0)
    log = fly(missions.CLIMB, pilots.Climber(craft, best.speed), craft, fuel)
    assert log[0][7] - log[-1][7] == pytest.approx(best.fuel, rel=0.01)


def test_the_best_cruise_speed_is_near_the_minimum_of_fuel_per_kilometer():
    craft, fuel = standard(), 5000.0
    best = missions.best_cruise(craft.table, JET, 1, fuel)
    mass = JET.empty_mass + fuel
    burns = {V: missions.burn_per_km(craft, mass, best.height, V) for V in missions.CRUISE_SPEEDS}
    assert burns[best.speed] <= 1.03 * min(value for value in burns.values() if value)


@pytest.mark.parametrize("speed", [215.0, 240.0])
def test_flying_too_fast_is_explained_as_too_fast(speed):
    craft, fuel = standard(), 2500.0
    log = fly(missions.CRUISE, pilots.Cruiser(craft, missions.WAYPOINT, 8000.0, speed, dt=GAME_DT), craft, fuel)
    result = missions.judge(missions.CRUISE, craft, log)
    assert result.reasons[0] == "cruise_fast"
    text = " ".join(flight_missions.explanation(result, "pilot"))
    values = result.values
    extra = values["burned"] - values["best"]
    explained = values["steady"] * values["best"] + values["speedup"]  # drag at that speed, and the extra kinetic energy
    assert result.reasons[1] == "cruise_speedup" and 0.7 * extra < explained < 1.1 * extra
    assert f"{result.values['more'] * 100:.0f} % more fuel" in text and "faster than the best-efficiency speed" in text


# --- The debrief's numbers --------------------------------------------------------------------------------------------


def test_the_thin_air_debrief_is_run_cycles():
    craft = standard()
    log = fly(missions.THIN_AIR, pilots.Climber(craft, 200.0), craft, 2500.0)
    result = missions.judge(missions.THIN_AIR, craft, log)
    values, last = result.values, dict(zip(missions.LOG_FIELDS, log[-1]))
    assert values["F_ground"] == pytest.approx(run_cycle(DESIGN).performance.thrust)
    exact = flight_table.run_at(DESIGN, 1.0, last["h"], last["V"])
    assert values["F_top"] == pytest.approx(exact.performance.thrust)
    assert values["F_top"] < 0.5 * values["F_ground"]
    rho = fm.air(last["h"])[0] / fm.air(0.0)[0]
    assert values["rho_share"] == pytest.approx(rho)
    for level in ("pilot", "engineer"):
        text = flight_missions.explanation(result, level)[0]
        for number in (values["F_ground"] / 1000.0, values["F_top"] / 1000.0):
            assert f"{number:.1f} kN" in text
        assert "thinner" in text
    chart = flight_missions.chart_rows(missions.THIN_AIR, craft, log)
    assert chart[0][1] == pytest.approx(values["F_ground"] / 1000.0, rel=0.02)
    assert chart[-1][1] == pytest.approx(values["F_top"] / 1000.0)


def test_the_landing_is_judged_from_the_exact_touchdown():
    craft, pilot, states = standard(), pilots.Lander(standard()), []
    state, _ = missions.start(missions.LANDING, 2500.0)
    log = pilots.record(craft, state, pilot, 600.0, lambda now: states.append(now) or missions.finished(missions.LANDING, now), dt=GAME_DT)
    result, touch = missions.judge(missions.LANDING, craft, log), states[-1].touchdown
    assert (result.values["sink"], result.values["V_touch"], result.values["x_touch"]) == (touch["sink"], touch["V"], touch["x"])
    assert 0.0 < result.values["sink"] <= JET.sink_limit
    assert 0.0 <= result.values["x_touch"] <= result.values["x_stop"] <= JET.runway_length


@pytest.mark.parametrize("rows", [None, "log", [], [[0.0]], [ROW], [["x"] * len(ROW)] * 3,
                                  [[float("nan")] * len(ROW)] * 3, [ROW] * 9000])
def test_anything_that_is_not_a_flight_log_is_refused(rows):
    with pytest.raises(ValueError):
        missions.read_log(rows)


def test_a_claimed_goal_counts_only_if_the_log_shows_it():
    state, _ = missions.start(missions.CLIMB, 2500.0)
    rows = [pilots.snapshot(state, 0.0)] * 3
    assert not missions.judge(missions.CLIMB, standard(), rows).passed


# --- Words --------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_every_reason_has_words(level):
    source = Path(missions.__file__).read_text(encoding="utf-8")
    reasons = set(re.findall(r'"((?:climb|cruise|land)_[a-z_]+|thin|hot)"', source))
    reasons -= {"climb_3000", "cruise_", "thin_air"}
    if level == levels.EXPLORER:
        reasons = {name for name in reasons if not name.startswith("cruise")}
    words = flight_missions.words(level)
    if level == levels.EXPLORER:
        assert {name for name in reasons if f"why.{name}" not in words} == set()
    else:
        assert {name for name in reasons if f"why.{name}" not in words} <= {"cruise_distance"}


# --- The pages ------------------------------------------------------------------------------------------------------------


def open_page(page, title, level, **state):
    app = AppTest.from_file(APP, default_timeout=TIMEOUT)
    app.query_params["level"] = level
    for key, value in state.items():
        app.session_state[key] = value
    app.switch_page(page).run()
    assert not app.exception
    if title not in [item.value for item in app.title]:
        pytest.skip("this Streamlit version's AppTest cannot switch st.navigation pages (the app itself is unaffected)")
    return app


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
@pytest.mark.parametrize("won", [True, False])
def test_a_flown_mission_gets_its_debrief_and_its_status(level, won):
    mission = missions.CLIMB
    craft, fuel = standard(), 0.5 * JET.fuel_max
    pilot = scripted(mission, craft, fuel) if won else hands_off(mission)
    log = fly(mission, pilot, craft, fuel, seconds=400.0)
    title = flight.words(level)["title"]
    app = open_page("ui/pages/test_flight.py", title, level, **{flight_missions.START_KEY: mission})
    sent = json.loads(json.loads(app.get("component_instance")[0].proto.json_args)["payload"])
    assert sent["mission"]["key"] == mission and sent["mission"]["fields"] == list(missions.LOG_FIELDS)
    app.session_state[flight_missions.LOG_KEY] = {"event": "flight_log", "mission": mission, "id": sent["id"], "log": log}
    app.run()
    assert not app.exception
    words = flight_missions.words(level)
    assert words["debrief.title"] in [item.value for item in app.subheader]
    result = missions.judge(mission, craft, log, simple=level == levels.EXPLORER)
    shown = [item.value for item in app.markdown]
    assert all(text in shown for text in flight_missions.explanation(result, level))
    entry = app.session_state[level_missions.PROGRESS_KEY][level][flight_missions.PROGRESS + mission]
    assert entry["attempts"] == 1 and entry["passed"] == won
    app.run()  # a rerun shows the debrief again, but counts nothing twice
    assert app.session_state[level_missions.PROGRESS_KEY][level][flight_missions.PROGRESS + mission]["attempts"] == 1


def test_a_log_of_another_flight_is_ignored():
    app = open_page("ui/pages/test_flight.py", "Test Flight", "pilot", **{flight_missions.START_KEY: missions.CLIMB})
    app.session_state[flight_missions.LOG_KEY] = {"event": "flight_log", "mission": missions.CLIMB, "id": "other", "log": []}
    app.run()
    assert not app.exception and flight_missions.DEBRIEF_KEY not in app.session_state


def test_the_landing_mission_flies_one_engine():
    app = open_page("ui/pages/test_flight.py", "Test Flight", "pilot",
                    **{flight_missions.START_KEY: missions.LANDING, "flight_engines": 2})
    assert app.radio(key="flight_engines").disabled
    sent = json.loads(json.loads(app.get("component_instance")[0].proto.json_args)["payload"])
    assert sent["flight"]["engines"] == 1 and sent["mission"]["start"]["h"] == missions.APPROACH_HEIGHT


@pytest.mark.parametrize("level, page", [("explorer", "explorer_missions"), ("pilot", "pilot_missions"), ("engineer", "missions")])
def test_the_missions_pages_show_the_flights_and_their_status(level, page):
    title = "Missions" if level == "engineer" else content.section("missions", "page.title", level)
    entry = {"attempts": 2, "stars": 2, "best": 91.0, "passed": True, "levels": {}}
    app = open_page(f"ui/pages/{page}.py", title, level,
                    **{level_missions.PROGRESS_KEY: {level: {flight_missions.PROGRESS + missions.CLIMB: entry}}})
    words = flight_missions.words(level)
    for key in (missions.FREE, *missions.LEVEL_MISSIONS[level]):
        assert app.button(key=f"fly_{level}_{key}")
    assert not [item.value for item in app.markdown if "[[" in item.value]  # glossary marks are drawn as tooltips
    total = len(missions.LEVEL_MISSIONS[level])
    assert content.fill(words["cards.progress"], {"done": 1, "total": total}) in [item.value for item in app.caption]
    assert any(("91" in item.value) or (level == "explorer" and level_missions.stars_text(2) in item.value)
               for item in app.markdown if "kb-chip-done" in item.value)
