"""The Combustor Lab section on the Engineer combustor page, through the app (SPEC 16.2 and 16.6)."""

import pytest
from streamlit.testing.v1 import AppTest

from analysis import combustor_lab as cl
from thermo import EngineInputs
from ui.state import INPUT_DEFAULTS

TIMEOUT = 120  # s


def lab_page():
    def script():
        from ui import levels, part_view, state

        state.initialize()
        bench = state.FREE_PLAY
        design = levels.level_design(bench.design_inputs(), "engineer")
        part_view.render_engineer("combustor", design, 100.0)

    app = AppTest.from_function(script, default_timeout=TIMEOUT).run()
    assert not app.exception, [error.message for error in app.exception]
    return app


def metric(app, label):
    return next(item.value for item in app.metric if item.label == label)


def test_lab_opens_at_the_free_play_operating_point():
    app = lab_page()
    assert "Combustor Lab" in [header.value for header in app.subheader]
    expected = cl.evaluate(cl.from_operating_point(EngineInputs(**INPUT_DEFAULTS), 100.0))
    assert metric(app, "Exit T4 / P4") == f"{expected.T4:.0f} K"
    assert metric(app, "Primary zone T (equilibrium)") == f"{expected.T_primary:.0f} K"
    assert app.session_state["lab_fuel"] == pytest.approx(expected.settings.m_dot_f, abs=5e-4)
    assert any("Free Play uses 0 %" in item.value for item in app.info)


def test_quick_buttons_reach_blowout_and_overtemperature():
    app = lab_page()
    app.button(key="lab_go_lean").click().run()
    assert any("Flameout" in item.value for item in app.error)
    app.button(key="lab_go_rich").click().run()
    assert any("Turbine overtemperature" in item.value for item in app.error)
    assert any("Rich primary zone" in item.value for item in app.warning)
    app.button(key="lab_load").click().run()
    assert not app.exception


def test_every_control_changes_the_readings():
    app = lab_page()
    before = [(item.value, item.delta) for item in app.metric]
    for key, value in (("lab_primary", 30), ("lab_intermediate", 50), ("lab_air", 60.0), ("lab_altitude", 5000.0),
                       ("lab_fuel", 0.8)):
        app.slider(key=key).set_value(value).run()
        assert not app.exception
        after = [(item.value, item.delta) for item in app.metric]  # deltas carry the secondary readings
        assert after != before, key
        before = after
    app.slider(key="lab_loss").set_value(0.0).run()
    assert metric(app, "Hole jet speed") == "0 m/s"  # no pressure drop, no jets


# --- The animated cross-section (SPEC 16.2.2-16.2.4) ------------------------------------------------

import re  # noqa: E402
from pathlib import Path  # noqa: E402

from ui import combustor_lab as lab_view  # noqa: E402
from ui import content  # noqa: E402

SCRIPT = Path(lab_view.tc_component.FRONTEND) / "combustor.js"
WORDS = content.sections("combustor_lab", "engineer")
DESIGN = EngineInputs(**INPUT_DEFAULTS)


def sample_payload(kind="transition"):
    start = cl.from_operating_point(DESIGN, 100.0)
    end = cl.lean_target(start) if kind == "sweep" else start
    frames = tuple(cl.sweep(start, end)) if kind == "sweep" else (cl.evaluate(start),)
    return lab_view.payload(frames, 6.0 if kind == "sweep" else 0.0, 3, WORDS)


def test_every_field_the_drawing_reads_is_in_the_payload():
    script = SCRIPT.read_text(encoding="ascii")
    payload = sample_payload()
    frame = payload["frames"][0]
    for name in set(re.findall(r"\bP\.(\w+)", script)):
        assert name in payload, f"P.{name}"
    for name in set(re.findall(r"\bWd\.(\w+)", script)):
        assert name in payload["words"], f"Wd.{name}"
    for name in set(re.findall(r"\bG\.(\w+)", script)) - {"rows"}:
        assert name in payload["geometry"], f"G.{name}"
    for name in set(re.findall(r"\bG\.rows\.(\w+)", script)):
        assert name in payload["geometry"]["rows"], f"G.rows.{name}"
    for name in set(re.findall(r"\b(?:s|shown)\.(\w+)", script)):
        assert name in frame, f"frame field {name}"


def test_frames_are_model_states():
    payload = sample_payload("sweep")
    assert len(payload["frames"]) == cl.SWEEP_FRAMES and payload["duration"] == 6.0
    start = cl.from_operating_point(DESIGN, 100.0)
    states = cl.sweep(start, cl.lean_target(start))
    for frame, state in zip(payload["frames"], states):
        assert frame["flameout"] == state.flameout
        if not state.flameout:
            assert frame["T4"] == pytest.approx(state.T4, abs=0.01)
            assert frame["T"][-1] == pytest.approx(state.T4, abs=0.06)
            assert frame["Tp"] == pytest.approx(state.T_primary, abs=0.06)
        assert frame["phi_p"] == pytest.approx(state.phi_primary, abs=1e-4)
        assert frame["eff"] == pytest.approx(state.efficiency_factor, abs=1e-4)
    assert payload["frames"][-1]["flameout"] and payload["frames"][-1]["T4"] is None
    assert len(payload["x"]) == len(payload["frames"][0]["T"]) == cl.PROFILE_POINTS


def test_geometry_comes_from_the_zone_module():
    geometry = sample_payload()["geometry"]
    assert geometry["primary_end"] == cl.cz.PRIMARY_END
    assert geometry["rows"]["dilution"] == list(cl.cz.HOLE_ROWS["dilution"])
    assert (geometry["lean_blowout"], geometry["lean_unstable"]) == (0.35, 0.43)
    for row in geometry["rows"]["intermediate"]:
        assert cl.cz.INTERMEDIATE_SPAN[0] <= row <= cl.cz.INTERMEDIATE_SPAN[1]
    for row in geometry["rows"]["dilution"]:
        assert cl.cz.DILUTION_SPAN[0] <= row <= cl.cz.DILUTION_SPAN[1]


def test_unchanged_controls_keep_the_animation_and_changes_start_a_new_one():
    app = lab_page()
    first = app.session_state[lab_view.ANIM_KEY]["round"]
    app.run()
    assert app.session_state[lab_view.ANIM_KEY]["round"] == first  # same payload: the drawing is not restarted
    app.slider(key="lab_primary").set_value(30).run()
    anim = app.session_state[lab_view.ANIM_KEY]
    assert anim["round"] == first + 1 and anim["frames"] == cl.TRANSITION_FRAMES
    app.button(key="lab_go_rich").click().run()
    anim = app.session_state[lab_view.ANIM_KEY]
    assert anim["frames"] == cl.SWEEP_FRAMES and anim["seconds"] == lab_view.SWEEP_SECONDS
    app.run()
    assert app.session_state[lab_view.ANIM_KEY]["round"] == anim["round"]  # the sweep's end matches the slider
    components = app.get("component_instance")
    assert len(components) == 1  # the combustor drawing (AppTest 1.44 does not report its key)
    assert components[0].key in (None, lab_view.COMPONENT_KEY)


def test_explanations_cover_every_zone_and_the_misconceptions():
    app = lab_page()
    text = " ".join(item.value for item in app.markdown)
    for words in ("Primary zone", "Intermediate (secondary) zone", "Dilution zone", "Common misconceptions",
                  "If it is undersized", "series of explosions", "fills the combustor"):
        assert words in text, words
    titles = [expander.label for expander in app.expander]
    for key in ("swirler", "prediffuser", "injector", "pattern", "turbine"):
        assert WORDS[f"{key}.title"] in titles


def test_free_play_offers_the_combustor_lab_when_the_combustor_is_focused():
    def script():
        import streamlit as st

        from ui import engine_view, levels, parts, state

        state.initialize()
        st.session_state[parts.FOCUS_KEY] = "combustor"
        design = levels.level_design(state.FREE_PLAY.design_inputs(), "engineer")
        engine_view.render_part_picker("engineer", "free_play", design)

    app = AppTest.from_function(script, default_timeout=TIMEOUT).run()
    assert not app.exception
    button = app.button(key="free_play_lab")
    assert "Combustor Lab" in button.label
    button.click().run()
    from ui import parts

    assert app.session_state[parts.NAVIGATE_KEY] == "combustor"
