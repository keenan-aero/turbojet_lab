"""Mission tests (SPEC 8.5): every mission can be passed, but not from its starting settings.

Achievability is proved with SciPy (the solvers in game/missions.py and fits in
this file), and on the actual slider grids the player uses (r_p in 0.5 steps, T4 in
10 K steps, whole-percent throttle). Each "start" test shows that the mission's
starting settings do not already pass. First Light is exempt from that rule in the
brief, but it starts at r_p = 30, where the engine cannot idle, so it fails too.
"""

import random
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import minimize_scalar
from streamlit.testing.v1 import AppTest

from game import diagnosis
from game import missions as m
from game.scoring import accuracy_points, inverse_share_points, share_points
from thermo import EngineInputs
from thermo.constants import T3_LIMIT
from ui import mission_state
from ui.state import CONTROL_DEFAULTS, FREE_PLAY, MISSION

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = 120  # s
OPERATE = [mission for mission in m.MISSIONS if mission.kind == "operate"]

# Settings on the slider grids that pass each mission (also the play-through given to the student).
WALKTHROUGH = {
    "first_light": {"r_p": 6.0},
    "takeoff": {"r_p": 10.0, "T4": 1540.0, "throttle": 100},
    "fuel_miser": {"r_p": 36.5, "T4": 1400.0},
    "hot_day": {"r_p": 11.0, "T4": 1610.0, "throttle": 100},
    "cruise": {"r_p": 40.0, "throttle": 55},
}


def attempt(mission, **controls):
    """Score a mission with some controls changed from its starting settings."""
    design, throttle = mission.start_point()
    throttle = controls.pop("throttle", throttle)
    return mission.evaluate(replace(design, **controls), throttle)


# --- Every operating mission: achievable, not passed at the start, honest scoring ----------------


@pytest.mark.parametrize("mission", OPERATE, ids=lambda mission: mission.id)
def test_starting_settings_do_not_pass(mission):
    design, throttle = mission.start_point()
    debrief = mission.evaluate(design, throttle)
    assert not debrief.passed
    assert debrief.score < 100.0


@pytest.mark.parametrize("mission", OPERATE, ids=lambda mission: mission.id)
def test_walkthrough_on_the_slider_grid_passes(mission):
    debrief = attempt(mission, **WALKTHROUGH[mission.id])
    assert debrief.passed, debrief.criteria
    assert debrief.score >= 95.0


@pytest.mark.parametrize("mission", OPERATE, ids=lambda mission: mission.id)
def test_scores_are_bounded_and_add_up(mission):
    for controls in (WALKTHROUGH[mission.id], {}):
        debrief = attempt(mission, **dict(controls))
        assert 0.0 <= debrief.score <= 100.0
        assert debrief.score == pytest.approx(round(sum(item.points for item in debrief.breakdown), 1), abs=0.05)
        for item in debrief.breakdown:
            assert 0.0 <= item.points <= item.max_points
        assert debrief.passed == all(criterion.met for criterion in debrief.criteria)


@pytest.mark.parametrize("mission", OPERATE, ids=lambda mission: mission.id)
def test_locked_controls_cannot_change_the_result(mission):
    """A locked input changed behind the mission's back is put back before scoring."""
    honest = attempt(mission, **WALKTHROUGH[mission.id])
    controls = dict(WALKTHROUGH[mission.id])
    throttle = controls.pop("throttle", mission.start_point()[1])
    design = replace(mission.start_point()[0], **controls)
    cheat = replace(design, m_dot_a=200.0, eta_c=1.0, eta_t=1.0, eta_n=1.0, T_blade_limit=2100.0)
    cheated = mission.evaluate(cheat, throttle)
    assert cheated.score == honest.score
    assert cheated.summary == honest.summary


def test_unlocked_controls_are_only_the_ones_each_mission_needs():
    assert m.FIRST_LIGHT.unlocked == {"r_p"}
    assert m.TAKEOFF.unlocked == m.HOT_DAY.unlocked == {"throttle", "T4", "r_p"}
    assert m.FUEL_MISER.unlocked == {"T4", "r_p"}
    assert m.CRUISE.unlocked == {"r_p", "throttle"}
    assert m.DIAGNOSIS.unlocked == frozenset()
    for mission in m.MISSIONS:
        assert not mission.unlocked & {"m_dot_a", "eta_c", "eta_t", "eta_n", "eta_d", "T_blade_limit", "gas_model"}
        assert mission.allowed - mission.unlocked == {"tau"}  # tau only changes the animation


def test_debriefs_quote_the_attempt_numbers():
    debrief = attempt(m.TAKEOFF, r_p=12.0, T4=1600.0)
    result = m.steady_point(EngineInputs(r_p=12.0, T4=1600.0), 100)
    T4 = result.stations["4"].T
    thrust = result.performance.thrust / 1000.0
    assert f"T4 was {T4:.0f} K, {1650 - T4:.0f} K below the 1650 K blade limit" in debrief.explanation
    assert f"{thrust:.2f} kN" in debrief.explanation
    miser = attempt(m.FUEL_MISER, r_p=20.0, T4=1250.0)
    assert "your T3 was" in miser.explanation and "r_p = 20.0" in miser.explanation


# --- Mission 1: First Light -----------------------------------------------------------------------------


def test_first_light_solver_and_limits():
    best_r_p, best_npr = m.first_light_optimum()
    highest = m.first_light_highest_r_p()
    assert 3.0 < best_r_p < 10.0 and best_npr > 1.8
    assert attempt(m.FIRST_LIGHT, r_p=best_r_p).score == pytest.approx(100.0, abs=0.1)
    assert attempt(m.FIRST_LIGHT, r_p=highest - 0.5).breakdown[0].points == m.LIT_POINTS  # lit, little margin
    assert not attempt(m.FIRST_LIGHT, r_p=highest + 0.5).passed  # no thrust at idle
    assert not attempt(m.FIRST_LIGHT, r_p=highest - 0.5).passed  # lit but below the stability margin
    assert m.FIRST_LIGHT.start_point()[1] == 0 and m.FIRST_LIGHT.start_point()[0].r_p == 30.0


# --- Missions 2 and 4: thrust with temperature margin --------------------------------------------------


@pytest.mark.parametrize("mission", [m.TAKEOFF, m.HOT_DAY], ids=lambda mission: mission.id)
def test_thrust_missions_are_achievable_at_the_solver_optimum(mission):
    design, _ = mission.start_point()
    r_p, T4 = m.least_T4_for_thrust(m.TAKEOFF_THRUST, design.delta_T_amb)
    debrief = attempt(mission, r_p=r_p, T4=T4)
    assert debrief.passed and debrief.score == pytest.approx(100.0, abs=0.1)
    # The solver's choice really is the least T4: neighboring pressure ratios need more.
    for other in (r_p - 2.0, r_p + 2.0):
        assert m.required_T4(design, other, m.TAKEOFF_THRUST) > T4


def test_hot_day_needs_more_temperature_and_leaves_less_margin():
    _, standard = m.least_T4_for_thrust(m.TAKEOFF_THRUST, 0.0)
    _, hot = m.least_T4_for_thrust(m.TAKEOFF_THRUST, m.HOT_DAY_OFFSET)
    assert hot - standard > 50.0
    assert hot < 1650.0  # still achievable below the blade limit
    # The takeoff walkthrough does not work on the hot day.
    assert not attempt(m.HOT_DAY, **WALKTHROUGH["takeoff"]).passed


def test_overtemperature_and_off_target_fail():
    hot = attempt(m.TAKEOFF, r_p=4.0, T4=1700.0)
    assert not hot.criteria[1].met and not hot.passed
    low = attempt(m.TAKEOFF, r_p=12.0, T4=1450.0)
    assert not low.criteria[0].met and low.breakdown[1].points == 0.0


def test_more_margin_scores_more_on_target():
    worse = attempt(m.TAKEOFF, r_p=8.0, T4=1560.0)
    better = attempt(m.TAKEOFF, **WALKTHROUGH["takeoff"])
    assert worse.passed and better.score > worse.score


# --- Mission 3: Fuel Miser ---------------------------------------------------------------------------


def test_fuel_miser_optimum_sits_at_the_compressor_discharge_limit():
    r_p, T4, tsfc = m.fuel_miser_optimum()
    assert r_p == pytest.approx(m.r_p_at_compressor_limit(), rel=1e-3)
    result = m.steady_point(EngineInputs(r_p=r_p, T4=T4), 100)
    assert result.stations["3"].T == pytest.approx(T3_LIMIT, abs=0.5)
    assert result.performance.thrust / 1000.0 == pytest.approx(m.MISER_THRUST * 0.98, rel=1e-6)
    assert attempt(m.FUEL_MISER, r_p=r_p, T4=T4).score == pytest.approx(100.0, abs=0.1)


def test_fuel_miser_rewards_pressure_ratio_and_enforces_the_t3_limit():
    low = attempt(m.FUEL_MISER, r_p=12.0, T4=1237.0)  # on target but a poor cycle
    assert low.criteria[0].met and not low.passed and low.score < 90.0
    over = attempt(m.FUEL_MISER, r_p=40.0, T4=1435.0)  # on target, T3 above 900 K
    assert not over.criteria[1].met and over.score == 0.0


# --- Mission 5: Cruise at 11 km ---------------------------------------------------------------------


def test_cruise_optimum_is_an_interior_throttle_not_a_thrust_limit():
    r_p, throttle, eta = m.cruise_optimum()
    assert 0.0 < throttle < 100.0
    result = m.steady_point(m.cruise_design(r_p), throttle)
    assert result.performance.thrust / 1000.0 > m.CRUISE_MIN_THRUST  # the thrust constraint is not what stops you
    # Overall efficiency falls on both sides of the best throttle: the eta_th vs eta_p trade-off.
    for other in (throttle - 15.0, throttle + 25.0):
        assert m.steady_point(m.cruise_design(r_p), other).performance.eta_o < eta


def test_cruise_full_throttle_and_starved_engine_fail():
    assert not attempt(m.CRUISE, r_p=40.0, throttle=100).passed  # too hot a jet
    starved = attempt(m.CRUISE, r_p=40.0, throttle=20)
    assert not starved.criteria[0].met and starved.score == 0.0


# --- Mission 6: Engine Diagnosis --------------------------------------------------------------------------


def station_data(result):
    """Return the observable station temperatures and pressures as one vector."""
    return np.array([value for key in ("0", "2", "3", "4", "5", "6") for value in (result.stations[key].T,
                                                                                    result.stations[key].P)])


def fit_residual(component, observed):
    """Fit one component's parameter so the station data match; return the best relative residual."""
    field = diagnosis.FAULT_FIELDS[component]
    base, throttle = diagnosis.healthy_engine()
    bounds = (0.0, 0.2) if component == "combustor" else (0.5, 1.0)

    def misfit(value):
        predicted = station_data(m.steady_point(replace(base, **{field: value}), throttle))
        return float(np.max(np.abs(predicted - observed) / np.abs(observed)))

    return minimize_scalar(misfit, bounds=bounds, method="bounded", options={"xatol": 1e-9}).fun


@pytest.mark.parametrize("component", diagnosis.COMPONENTS)
def test_every_fault_is_identifiable_from_the_station_data_with_scipy(component):
    """Only the faulty component's parameter can reproduce the observed stations."""
    rng = random.Random(component)
    low, high = diagnosis.FAULT_RANGES[component]
    for value in (low, high, round(rng.uniform(low, high), 3)):
        fault = diagnosis.Fault(component, value)
        observed = station_data(m.steady_point(*diagnosis.faulty_engine(fault)))
        residuals = {candidate: fit_residual(candidate, observed) for candidate in diagnosis.COMPONENTS}
        assert residuals[component] < 1e-7
        for candidate, residual in residuals.items():
            if candidate != component:
                assert residual > 1e-3, (candidate, residual)


@pytest.mark.parametrize("component", diagnosis.COMPONENTS)
def test_worked_station_values_single_out_the_fault(component):
    fault = diagnosis.Fault(component, diagnosis.FAULT_RANGES[component][1])
    result = m.steady_point(*diagnosis.faulty_engine(fault))
    assert result.valid and not result.warnings  # no warning gives the answer away
    nominal = diagnosis.nominal_values()
    implied = diagnosis.implied_values(result)
    for candidate, (value, formula) in implied.items():
        if candidate == component:
            assert value == pytest.approx(fault.value, abs=1e-9)
            assert abs(value - nominal[candidate]) >= 0.07
        else:
            assert value == pytest.approx(nominal[candidate], abs=1e-9)
        assert formula.endswith(f"{value:.3f}")


def test_random_faults_cover_every_component_within_their_ranges():
    rng = random.Random(310)
    faults = [diagnosis.random_fault(rng) for _ in range(300)]
    assert {fault.component for fault in faults} == set(diagnosis.COMPONENTS)
    for fault in faults:
        low, high = diagnosis.FAULT_RANGES[fault.component]
        assert low <= fault.value <= high


def test_hints_clear_the_wrong_guess_and_point_to_the_right_stations():
    fault = diagnosis.Fault("turbine", 0.70)
    result = m.steady_point(*diagnosis.faulty_engine(fault))
    first = diagnosis.hint(fault, result, "compressor", 1)
    assert first.startswith("Not the compressor") and "matches its healthy 0.85" in first
    assert "stations 4 and 5 and the ideal point 5s" in first
    assert "Worked out" not in first
    second = diagnosis.hint(fault, result, "nozzle", 2)
    assert "Worked out: (T4 - T5)/(T4 - T5s)" in second and "= 0.700" in second


def test_diagnosis_score_falls_with_guesses_and_needs_the_right_answer():
    fault = diagnosis.Fault("nozzle", 0.80)
    result = m.steady_point(*diagnosis.faulty_engine(fault))
    scores = [diagnosis.debrief(fault, ["turbine"] * (n - 1) + ["nozzle"], result).score for n in range(1, 7)]
    assert scores == [100.0, 70.0, 45.0, 25.0, 10.0, 10.0]
    wrong = diagnosis.debrief(fault, ["turbine"], result)
    assert not wrong.passed
    right = diagnosis.debrief(fault, ["nozzle"], result)
    assert right.passed and "V6 =" in right.explanation and "eta_n = 0.800" in right.explanation


# --- Scoring helpers ----------------------------------------------------------------------------------------


def test_scoring_helpers():
    assert accuracy_points(45.0, 45.0, 0.02, 40.0) == 40.0
    assert accuracy_points(45.45, 45.0, 0.02, 40.0) == pytest.approx(20.0)
    assert accuracy_points(46.0, 45.0, 0.02, 40.0) == 0.0
    assert share_points(50.0, 100.0, 60.0) == 30.0 and share_points(150.0, 100.0, 60.0) == 60.0
    assert share_points(-5.0, 100.0, 60.0) == 0.0
    assert inverse_share_points(20.0, 18.0, 100.0) == pytest.approx(90.0) and inverse_share_points(None, 18.0, 100.0) == 0


# --- Mission mode in the app (AppTest) ------------------------------------------------------------------------


@pytest.fixture
def app():
    test = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    test.switch_page("ui/pages/missions.py").run()
    if [title.value for title in test.title] != ["Missions"]:
        pytest.skip("this Streamlit version's AppTest cannot switch st.navigation pages")
    return test


def settle(app):
    """Move the spool-up playback's start into the past, as if the browser had finished playing it."""
    transient = app.session_state[MISSION.transient_key]
    if transient is not None:
        app.session_state[MISSION.transient_key] = replace(transient, start_wall=transient.start_wall - 1000.0)


def test_mission_select_lists_every_mission_with_its_status(app):
    assert not app.exception
    expected = [f"{x.number}. {x.title}" for x in m.MISSIONS] + ["7. Predict Then Verify",  # SPEC 15.5
                                                                 "8. Timed Failure Diagnosis",  # 14.8
                                                                 "9. Budget Engine mission"]  # 14.7.3
    titles = [header.value for header in app.subheader]
    assert titles[:len(expected) + 1] == expected + ["Test Flight missions"]  # SPEC 17.8; its cards follow
    assert sum("Not attempted" in item.value for item in app.markdown) == len(expected)


def test_each_mission_locks_the_controls_it_does_not_allow(app):
    for mission in OPERATE:
        app.button(key=f"start_{mission.id}").click().run()
        assert not app.exception
        for name in ("altitude", "V0", "delta_T_amb", "r_p", "T4", "m_dot_a"):
            assert app.slider(key=MISSION.control_key(name)).disabled == (name not in mission.allowed), (mission.id, name)
        assert app.slider(key=MISSION.control_key("throttle")).disabled == ("throttle" not in mission.allowed)
        app.button(key="btn_leave").click().run()


def test_play_takeoff_to_completion(app):
    app.button(key="start_takeoff").click().run()
    for name, value in WALKTHROUGH["takeoff"].items():
        app.slider(key=MISSION.control_key(name)).set_value(value).run()
    app.button(key="btn_submit").click().run()
    assert any("Start the engine first" in item.value for item in app.info)
    app.button(key="btn_start").click().run()
    app.button(key="btn_submit").click().run()
    assert any("still spooling up" in item.value for item in app.info)
    assert app.session_state[mission_state.DEBRIEF_KEY] is None
    settle(app)
    app.button(key="btn_submit").click().run()
    debrief = app.session_state[mission_state.DEBRIEF_KEY]
    assert debrief.passed and debrief.score >= 95.0
    assert any("MISSION COMPLETE" in item.value for item in app.success)
    assert app.session_state[mission_state.BEST_KEY]["takeoff"] == debrief.score
    app.button(key="btn_leave").click().run()
    assert any("Completed: best score" in item.value for item in app.markdown)


def test_missions_do_not_touch_the_free_play_settings(app):
    before = {name: app.session_state[FREE_PLAY.control_key(name)] for name in CONTROL_DEFAULTS}
    app.button(key="start_hot_day").click().run()
    app.slider(key=MISSION.control_key("r_p")).set_value(20.0).run()
    after = {name: app.session_state[FREE_PLAY.control_key(name)] for name in CONTROL_DEFAULTS}
    assert before == after
    assert app.session_state[MISSION.control_key("delta_T_amb")] == m.HOT_DAY_OFFSET


def test_play_engine_diagnosis_with_a_wrong_guess_first(app):
    app.button(key="start_diagnosis").click().run()
    assert not app.exception
    assert not [expander for expander in app.expander if expander.label == "Advanced"]  # efficiencies hidden
    fault = app.session_state[mission_state.FAULT_KEY]
    assert app.session_state[MISSION.control_key(fault.field)] == fault.value
    app.button(key="btn_start").click().run()
    settle(app)
    wrong = next(component for component in diagnosis.COMPONENTS if component != fault.component)
    app.radio(key=mission_state.GUESS_WIDGET_KEY).set_value(wrong).run()
    app.button(key="btn_diagnose").click().run()
    assert any("WRONG GUESS 1" in item.value for item in app.warning)
    app.radio(key=mission_state.GUESS_WIDGET_KEY).set_value(fault.component).run()
    app.button(key="btn_diagnose").click().run()
    debrief = app.session_state[mission_state.DEBRIEF_KEY]
    assert debrief.passed and debrief.score == 70.0
    assert not [tab for tab in app.tabs if tab.label == "Component performance"]  # no giveaway table
    app.button(key="btn_new_engine").click().run()
    assert app.session_state[mission_state.DEBRIEF_KEY] is None


# --- SPEC 15.5: the missions of each level are achievable and not passed by their defaults ------------------


def test_build_the_engine_is_achievable_and_starts_unbuilt():
    from game import build_engine

    for level in build_engine.LEVELS:
        assert build_engine.check(level, *build_engine.correct_arrangement(level)).correct
        assert not build_engine.check(level, [None] * 5, None, [None] * 5).correct  # the starting board is empty


def test_follow_the_air_is_achievable_and_starts_untapped():
    from game import explorer_missions as e

    done = ()
    for part in e.AIR_ORDER:
        right, done = e.follow_tap(done, part)
        assert right
    assert e.follow_finished(done) and not e.follow_finished(())
    assert e.follow_tap((), "compressor") == (False, ())  # the inlet comes first


def test_first_flight_is_achievable_but_not_at_its_starting_idle():
    from game import explorer_missions as e
    from ui import levels

    design = levels.level_design(EngineInputs(), "explorer")
    least = e.least_takeoff_throttle(design)
    assert least is not None and 50 < least < 100  # most, but not all, of the throttle
    assert not e.flight_check(design, e.FLIGHT_START_THROTTLE).took_off
    assert e.flight_check(design, least).took_off and not e.flight_check(design, least - 1).took_off
    assert e.flight_check(design, least).stars == 3  # just enough push earns three stars
    assert e.flight_check(design, 100).stars < 3


def test_station_detective_is_achievable_and_starts_empty():
    from game import station_detective as sd

    result = m.steady_point(EngineInputs(), 100)
    deck = sd.cards(result, random.Random(4))
    key = sd.answer_key(result)
    solution = {}
    for slot, text in key.items():
        solution[slot] = next(card["id"] for card in deck if card["label"] == text and card["id"] not in solution.values())
    assert sd.solved(sd.check(solution, deck, result))
    assert not sd.solved(sd.check({}, deck, result))


def test_predict_then_verify_is_achievable_and_not_passed_without_answers():
    from game import predict

    question = predict.new_question("V6", random.Random(5))
    assert predict.check(question, question.answer) and not predict.check(question, None)
    assert predict.PASS_COUNT >= 1


@pytest.mark.parametrize("mission_id", ["takeoff", "hot_day", "cruise"])
def test_pilot_guided_missions_reuse_the_proven_engineer_scoring(mission_id):
    from ui import pilot_missions

    assert mission_id in pilot_missions.GUIDED
    mission = m.MISSIONS_BY_ID[mission_id]
    assert not mission.evaluate(*mission.start_point()).passed  # same proof as the Engineer mission


# --- Phase 10 missions: achievable and not passed by default (SPEC 14.8) ----------------------------------


def test_dont_melt_it_is_achievable_and_not_passed_at_the_start():
    from dataclasses import replace

    from game import explorer_missions as em
    from ui.state import INPUT_DEFAULTS

    design = EngineInputs(**INPUT_DEFAULTS)
    start = em.melt_check(replace(design, T4=em.MELT_START["T4"]), em.MELT_START["throttle"])
    assert not start.reached and start.stars == 0
    best = em.melt_check(replace(design, T4=1560.0), 100)
    assert best.reached and not best.melted and best.stars == 3
    assert em.melt_check(replace(design, T4=1640.0), 100).stars == 2
    assert em.melt_check(replace(design, T4=1700.0), 100).melted
    # The goal needs a hotter fire than the default: full throttle at the default T4 falls short.
    assert not em.melt_check(design, 100).reached
    low, high = em.MELT_FIRE_RANGE
    assert low < 1535.0 < design.T_blade_limit < high


def test_what_went_wrong_is_achievable_and_not_passed_by_default():
    import random

    from game import failures

    case = failures.new_case(EngineInputs(), random.Random(4))
    assert failures.check(case, case.failure)
    assert not failures.check(case, None)


def test_timed_diagnosis_scoring():
    from ui import timed_diagnosis as td

    assert td.time_factor(10.0) == 1.0 and td.time_factor(60.0) == 1.0
    assert td.time_factor(120.0) == pytest.approx(0.75)
    assert td.time_factor(180.0) == 0.5 and td.time_factor(1000.0) == 0.5
    assert td.score(1, 30.0) == 100.0 and td.score(2, 30.0) == 70.0
    assert td.score(1, 200.0) == 50.0  # passes (50) even when slow on the first guess
    assert td.score(3, 200.0) < td.PASS_SCORE
