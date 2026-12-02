"""Pilot learn panels: the "Why?" explainers and the Brayton introduction (SPEC 14.4)."""

import re
from dataclasses import replace
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from game.missions import steady_point
from thermo import EngineInputs
from thermo.atmosphere import ambient_conditions
from ui import content, learn, levels
from ui.state import INPUT_DEFAULTS

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = 120  # s
DESIGN = levels.level_design(EngineInputs(**INPUT_DEFAULTS), "pilot")
WORDS = content.sections("engine", "pilot")


def test_density_ratio_is_the_isa_value():
    high = replace(DESIGN, altitude=11000.0)
    T, P = ambient_conditions(11000.0, 0.0)
    T0, P0 = ambient_conditions(0.0, 0.0)
    assert learn.density_ratio(high) == pytest.approx((P / T) / (P0 / T0))
    assert 0.25 < learn.density_ratio(high) < 0.35


def test_the_altitude_explanation_matches_this_model():
    # Fly the Engine feeds a fixed air mass flow, so thrust does not fall with altitude here;
    # the text must say so rather than claim the real-engine trend.
    low = steady_point(DESIGN, 100).performance.thrust
    high = steady_point(replace(DESIGN, altitude=11000.0), 100).performance.thrust
    assert not DESIGN.scale_mass_flow_with_density and high > low
    assert "does not fall with altitude" in WORDS["why.altitude"]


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
