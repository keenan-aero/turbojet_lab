"""Pilot learn panels: the "Why?" explainers and the Brayton introduction (SPEC 14.4)."""

import re
from dataclasses import replace
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from game.missions import steady_point
from thermo import EngineInputs, run_cycle
from thermo.atmosphere import ambient_conditions, density_scaled_mass_flow
from thermo.dynamics import spool_fraction
from ui import content, learn, levels
from ui.operating import operating_inputs
from ui.state import INPUT_DEFAULTS

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = 120  # s
DESIGN = learn.fly_design(EngineInputs(**INPUT_DEFAULTS))  # the engine Fly the Engine runs
WORDS = content.sections("engine", "pilot")
ALTITUDES = (0.0, 3000.0, 6000.0, 9000.0, 11000.0, 13000.0)  # m


def test_density_ratio_is_the_isa_value():
    high = replace(DESIGN, altitude=11000.0)
    T, P = ambient_conditions(11000.0, 0.0)
    T0, P0 = ambient_conditions(0.0, 0.0)
    assert learn.density_ratio(high) == pytest.approx((P / T) / (P0 / T0))
    assert 0.25 < learn.density_ratio(high) < 0.35


def test_the_altitude_explanation_matches_this_model():
    # Fly the Engine scales its air flow with the ambient density (the Cruise mission's
    # setting), so thrust falls with altitude and the text says so.
    low = steady_point(DESIGN, 100).performance.thrust
    high = steady_point(replace(DESIGN, altitude=11000.0), 100).performance.thrust
    assert DESIGN.scale_mass_flow_with_density and high < low
    assert "thrust falls as you climb" in WORDS["why.altitude"]
    assert "does not fall with altitude" not in WORDS["why.altitude"]


def test_fly_design_keeps_the_pilot_engine_and_only_scales_the_air_flow():
    pilot = levels.level_design(EngineInputs(**INPUT_DEFAULTS), "pilot")
    assert DESIGN == replace(pilot, scale_mass_flow_with_density=True)


@pytest.mark.parametrize("throttle", (40, 70, 100))
@pytest.mark.parametrize("speed", (0.0, 250.0))
def test_thrust_falls_with_altitude_on_fly_the_engine(throttle, speed):
    thrusts = []
    for altitude in ALTITUDES:
        design = replace(DESIGN, altitude=altitude, V0=speed)
        result = run_cycle(operating_inputs(design, throttle))
        # Actual air flow = design flow x spool fraction x (rho0 / rho_SL), the cycle's own helper.
        T0, P0 = ambient_conditions(altitude, 0.0)
        spool = spool_fraction(result.inputs.T4, design.T4)
        assert result.m_dot_a == pytest.approx(density_scaled_mass_flow(design.m_dot_a * spool, T0, P0), rel=1e-12)
        thrusts.append(result.performance.thrust)
    assert all(later < earlier for earlier, later in zip(thrusts, thrusts[1:])), thrusts


def test_fly_the_engine_page_shows_the_actual_air_flow_and_less_thrust_up_high():
    app = AppTest.from_file(APP, default_timeout=TIMEOUT)
    app.query_params["level"] = "pilot"
    app.run()
    app.switch_page("ui/pages/pilot_engine.py").run()
    if WORDS["title"] not in [title.value for title in app.title]:
        pytest.skip("this AppTest version cannot switch st.navigation pages")
    app.button(key="btn_start").click().run()
    assert not app.exception

    def readings():
        metrics = {item.label: item.value for item in app.metric}
        return float(metrics["Thrust"].split()[0].replace(",", "")), metrics[WORDS["air_flow.label"]]

    thrust_low, air_low = readings()
    app.slider(key="ctl_altitude").set_value(11000.0).run()
    assert not app.exception
    thrust_high, air_high = readings()
    assert thrust_high < thrust_low
    for altitude, air in ((0.0, air_low), (11000.0, air_high)):
        result = run_cycle(operating_inputs(replace(DESIGN, altitude=altitude), 100))
        assert air == f"{result.m_dot_a:,.1f} kg/s"
    assert any(f"Design: {DESIGN.m_dot_a:,.0f} kg/s" in item.value for item in app.caption)
    # The console readout above the engine quotes the same density-scaled air flow.
    readout = " ".join(item.value for item in app.markdown if "tc-readout" in item.value)
    assert f"x 0.30 air density = {air_high}" in readout


def test_every_placeholder_is_filled():
    result = steady_point(DESIGN, 100)
    values = {**learn.why_values(result, DESIGN, 2.5), **learn.brayton_values(result)}
    for key, text in WORDS.items():
        if key.startswith(("why.", "brayton.")):
            assert not re.search(r"\{\w+\}", content.fill(text, values)), key


def test_fly_the_engine_panels_render():
    # A function script, because AppTest 1.44 does not stay on a page reached by switch_page.
    def script():
        from game.missions import steady_point
        from thermo import EngineInputs
        from ui import content, learn, levels
        from ui.state import INPUT_DEFAULTS

        design = levels.level_design(EngineInputs(**INPUT_DEFAULTS), "pilot")
        words = content.sections("engine", "pilot")
        learn.render_why(steady_point(design, 100), design, 2.5, words)
        learn.render_brayton(design, 100, words)

    app = AppTest.from_function(script, default_timeout=TIMEOUT).run()
    assert not app.exception
    # AppTest 1.44 reports an expander with an icon as a status element
    titles = [item.label for item in app.expander] + [item.label for item in getattr(app, "status", [])]
    for topic in ("thrust", "altitude", "efficiency", "cost"):
        assert WORDS[f"why.{topic}.title"] in titles
    assert WORDS["brayton.title"] in [header.value for header in app.subheader]
    text = " ".join(item.value for item in app.markdown)
    assert "Squeeze" in text and "Release" in text
