"""The Explorer, Pilot and new Engineer missions through the app (SPEC 15.5 and 15.7).

Board events (Build the Engine, Station Detective) come from the browser component,
which AppTest cannot drive, so they are fed to the same Python handlers the
component calls; the real drag, touch and tap paths are checked in headless Edge.
"""

from dataclasses import replace
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from game import build_engine
from game import missions as m
from ui import level_missions, predict_view
from ui.state import MISSION

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = 120  # s


def open_missions(level, page):
    app = AppTest.from_file(APP, default_timeout=TIMEOUT)
    app.query_params["level"] = level
    app.switch_page(page).run()
    assert not app.exception, [error.message for error in app.exception]
    if [title.value for title in app.title] != ["Missions"]:
        pytest.skip("this Streamlit version's AppTest cannot switch st.navigation pages")
    return app


def settle(app):
    """Move the spool-up playback's start into the past, as if the browser had finished playing it."""
    transient = app.session_state[MISSION.transient_key]
    if transient is not None:
        app.session_state[MISSION.transient_key] = replace(transient, start_wall=transient.start_wall - 1000.0)


def texts(app):
    return " ".join(item.value for kind in ("markdown", "success", "info", "warning") for item in getattr(app, kind))


def test_each_level_has_its_own_mission_select_screen():
    explorer = open_missions("explorer", "ui/pages/explorer_missions.py")
    assert [h.value for h in explorer.subheader][:7] == ["Build the Engine", "Follow the Air", "First Flight",
                                                   "Don't Melt It", "Pick Your Parts", "Fuel for the Trip",
                                                   "Test Flight missions"]  # SPEC 17.8
    pilot = open_missions("pilot", "ui/pages/pilot_missions.py")
    assert [h.value for h in pilot.subheader][:7] == ["Takeoff", "Hot Day", "Cruise", "Station Detective",
                                                "What Went Wrong?", "Budget Engine", "Test Flight missions"]


def test_follow_the_air_with_the_part_buttons_earns_stars():
    app = open_missions("explorer", "ui/pages/explorer_missions.py")
    app.button(key="explorer_start_follow_air").click().run()
    app.button(key="follow_part_compressor").click().run()  # wrong: the air comes in first
    assert "Not that one yet" in texts(app)
    for part in ("inlet", "compressor", "combustor", "turbine", "nozzle"):
        app.button(key=f"follow_part_{part}").click().run()
        assert not app.exception
    assert "followed the air all the way" in texts(app)
    entry = app.session_state[level_missions.PROGRESS_KEY]["explorer"]["follow_air"]
    assert entry["passed"] and entry["stars"] == 2  # one wrong tap


def test_first_flight_takes_off_with_enough_push():
    app = open_missions("explorer", "ui/pages/explorer_missions.py")
    app.button(key="explorer_start_first_flight").click().run()
    assert app.slider(key=MISSION.control_key("throttle")).value == 0
    app.button(key="btn_start").click().run()
    settle(app)
    app.button(key="flight_take_off").click().run()
    assert "Not enough push yet" in texts(app)  # idle is not enough
    app.slider(key=MISSION.control_key("throttle")).set_value(76).run()
    settle(app)
    app.button(key="flight_take_off").click().run()
    assert "You took off" in texts(app)
    assert app.session_state[level_missions.PROGRESS_KEY]["explorer"]["first_flight"]["stars"] == 3


def test_build_the_engine_level_1_cannot_go_wrong():
    def script():
        import streamlit as st

        from ui import explorer_missions, state

        state.initialize()
        if "ready" not in st.session_state:
            st.session_state.ready = True
            explorer_missions.set_up_build()
        event = st.session_state.pop("fake_event", None)
        if event is not None:
            explorer_missions.on_build_event(event)
        explorer_missions.render_build()

    app = AppTest.from_function(script, default_timeout=TIMEOUT).run()
    parts = build_engine.MAIN_PARTS
    swapped = {"row0": parts[1], "row1": parts[0], "row2": parts[2], "row3": parts[3], "row4": parts[4]}
    for seq, placed in (("a", swapped), ("b", {"row0": parts[0]}), ("c", {})):
        app.session_state["fake_event"] = {"event": "test_run", "round": 1, "placed": placed, "elapsed": 5, "seq": seq}
        app.run()
        assert app.session_state["tc_build"]["tries"] == 0 and app.session_state["tc_build"]["verdict"] is None
    right = {f"row{index}": part for index, part in enumerate(parts)}
    app.session_state["fake_event"] = {"event": "test_run", "round": 1, "placed": right, "elapsed": 25, "seq": "d"}
    app.run()
    assert not app.exception and "It works" in texts(app)
    assert app.session_state["tc_build"]["stars"] == 3


def test_build_the_engine_judges_a_test_run():
    def script():
        import streamlit as st

        from ui import explorer_missions, state

        state.initialize()
        if "ready" not in st.session_state:
            st.session_state.ready = True
            explorer_missions.set_up_build()
            explorer_missions._pick_level(2)
        event = st.session_state.pop("fake_event", None)
        if event is not None:
            explorer_missions.on_build_event(event)
        explorer_missions.render_build()

    app = AppTest.from_function(script, default_timeout=TIMEOUT).run()
    connectors = {"axis": "shaft", "port2": "fuel_line"}
    wrong = {"row0": "inlet", "row1": "compressor", "row2": "turbine", "row3": "combustor", "row4": "nozzle", **connectors}
    app.session_state["fake_event"] = {"event": "test_run", "round": 2, "placed": wrong, "elapsed": 20, "seq": "x"}
    app.run()
    assert "is in the wrong spot" in texts(app)
    right = {**{f"row{index}": part for index, part in enumerate(build_engine.MAIN_PARTS)}, **connectors}
    app.session_state["fake_event"] = {"event": "test_run", "round": 2, "placed": right, "elapsed": 25, "seq": "y"}
    app.run()
    assert not app.exception
    assert "It works" in texts(app) and "cars weigh" in texts(app)
    assert app.session_state["tc_build"]["stars"] == 2  # second try
    stale = {"event": "test_run", "round": 99, "placed": wrong, "elapsed": 1, "seq": "z"}
    app.session_state["fake_event"] = stale
    app.run()
    assert app.session_state["tc_build"]["tries"] == 2  # an old board's event is ignored


def test_build_the_engine_gives_a_hint_after_two_wrong_tries():
    def script():
        import streamlit as st

        from ui import explorer_missions, state

        state.initialize()
        if "ready" not in st.session_state:
            st.session_state.ready = True
            explorer_missions.set_up_build()
            explorer_missions._pick_level(2)
        event = st.session_state.pop("fake_event", None)
        if event is not None:
            explorer_missions.on_build_event(event)
        explorer_missions.render_build()

    app = AppTest.from_function(script, default_timeout=TIMEOUT).run()
    for seq in ("a", "b"):
        app.session_state["fake_event"] = {"event": "test_run", "round": 2, "placed": {}, "elapsed": 5, "seq": seq}
        app.run()
    assert any("Hint" in item.value for item in app.warning)


def test_pilot_takeoff_with_plain_debrief():
    app = open_missions("pilot", "ui/pages/pilot_missions.py")
    app.button(key="pilot_start_takeoff").click().run()
    app.button(key="pilot_hint").click().run()
    assert "hotter turbine limit gives more thrust" in texts(app)
    app.slider(key=MISSION.control_key("r_p")).set_value(10.0).run()
    app.slider(key=MISSION.control_key("T4")).set_value(1540.0).run()
    app.button(key="btn_start").click().run()
    settle(app)
    app.button(key="pilot_submit").click().run()
    assert not app.exception
    assert "Mission complete" in texts(app)
    entry = app.session_state[level_missions.PROGRESS_KEY]["pilot"]["takeoff"]
    assert entry["passed"] and entry["best"] > 90


def test_station_detective_checks_against_the_model():
    def script():
        import streamlit as st

        from ui import pilot_missions, state

        state.initialize()
        if "ready" not in st.session_state:
            st.session_state.ready = True
            pilot_missions.set_up_detective()
        event = st.session_state.pop("fake_event", None)
        if event is not None:
            pilot_missions.on_detective_event(event)
        pilot_missions.render_detective()

    app = AppTest.from_function(script, default_timeout=TIMEOUT).run()
    state = app.session_state["tc_detective"]
    from game import station_detective as sd

    result = m.steady_point(*_detective_point(state))
    placed = {}
    for slot, text in sd.answer_key(result).items():
        placed[slot] = next(card["id"] for card in state["deck"] if card["label"] == text and card["id"] not in placed.values())
    app.session_state["fake_event"] = {"event": "check", "round": state["round"], "placed": placed, "seq": "s"}
    app.run()
    assert "Case solved" in texts(app)


def _detective_point(state):
    from thermo import EngineInputs

    return EngineInputs(**state["design"]), state["throttle"]


def test_predict_then_verify_checks_a_hand_calculation():
    app = open_missions("engineer", "ui/pages/missions.py")
    app.button(key="start_predict").click().run()
    state = app.session_state[predict_view.STATE]
    question = state["question"]
    app.number_input(key=f"predict_answer_{state['number']}").set_value(question.answer * 1.05).run()
    app.button(key="predict_check").click().run()
    assert any("Not within 1 %" in item.value for item in app.warning)
    app.number_input(key=f"predict_answer_{state['number']}").set_value(question.answer * 1.004).run()
    app.button(key="predict_check").click().run()
    assert any("Correct" in item.value for item in app.success)
    assert app.session_state[predict_view.STATE]["right"] == 1
    assert len(app.latex) > 2  # the givens and the worked solution


# --- Phase 10 missions (SPEC 14.8) -----------------------------------------------------------------------


def test_dont_melt_it_needs_push_without_overheating():
    from ui import badges, explorer_missions

    app = open_missions("explorer", "ui/pages/explorer_missions.py")
    app.button(key="explorer_start_dont_melt").click().run()
    app.button(key="melt_check").click().run()
    assert "Start the engine first" in texts(app)
    app.button(key="btn_start").click().run()
    settle(app)
    app.button(key="melt_check").click().run()
    assert "The goal is 45 kN" in texts(app)  # idle: not enough push
    app.slider(key=explorer_missions.MELT_FIRE_KEY).set_value(1400).run()  # 1673 K: past the 1650 K limit
    app.slider(key=MISSION.control_key("throttle")).set_value(100).run()
    settle(app)
    app.button(key="melt_check").click().run()
    assert "Too hot" in texts(app)
    app.slider(key=explorer_missions.MELT_FIRE_KEY).set_value(1290).run()  # 1563 K: enough push, cool margin
    settle(app)
    app.button(key="melt_check").click().run()
    assert not app.exception
    assert "You did it" in texts(app)
    assert app.session_state[level_missions.PROGRESS_KEY]["explorer"]["dont_melt"]["stars"] == 3
    assert "cool_headed" in app.session_state[badges.BADGES_KEY]


def test_what_went_wrong_scores_by_tries():
    from game import failures
    from ui import pilot_missions

    app = open_missions("pilot", "ui/pages/pilot_missions.py")
    app.button(key="pilot_start_what_went_wrong").click().run()
    case = app.session_state[pilot_missions.WRONG]["case"]
    wrong = next(choice for choice in failures.WHAT_WENT_WRONG if choice != case.failure)
    app.radio(key=pilot_missions.WRONG_PICK).set_value(wrong).run()
    app.button(key="wrong_check").click().run()
    assert any("Hint" in item.value for item in app.warning)
    app.radio(key=pilot_missions.WRONG_PICK).set_value(case.failure).run()
    app.button(key="wrong_check").click().run()
    assert not app.exception
    entry = app.session_state[level_missions.PROGRESS_KEY]["pilot"]["what_went_wrong"]
    assert entry["passed"] and entry["best"] == pilot_missions.WRONG_POINTS[1]
    assert len(app.dataframe) == 1


def test_timed_failure_diagnosis_scores_a_quick_right_answer():
    from ui import timed_diagnosis

    app = open_missions("engineer", "ui/pages/missions.py")
    app.button(key="start_timed").click().run()
    state = app.session_state[timed_diagnosis.STATE]
    fault = state["fault"]
    wrong = next(c for c in ("diffuser", "compressor", "combustor", "turbine", "nozzle") if c != fault.component)
    app.radio(key=timed_diagnosis.GUESS_KEY).set_value(wrong).run()
    app.button(key="timed_submit").click().run()
    assert any("WRONG GUESS 1" in item.value for item in app.warning)
    app.radio(key=timed_diagnosis.GUESS_KEY).set_value(fault.component).run()
    app.button(key="timed_submit").click().run()
    assert not app.exception
    state = app.session_state[timed_diagnosis.STATE]
    assert state["done"] and state["score"] == pytest.approx(70.0)  # second guess, well inside 60 s
    assert state["best"] == pytest.approx(70.0) and state["best_time"] < timed_diagnosis.FULL_TIME
    assert any("Passed" in item.value for item in app.success)
