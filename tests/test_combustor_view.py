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
