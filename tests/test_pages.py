"""Tests for the Comparison Lab builders and the Theory and Validation pages (SPEC 8.6-8.8)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from analysis.textbook_case import TEXTBOOK_CASE
from thermo import EngineInputs
from ui import comparison

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = 180  # s, the first Validation run computes every check


def open_page(page):
    app = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    app.switch_page(f"ui/pages/{page}.py").run()
    if len(app.title) and app.title[0].value == "Jet Engine Test Cell":
        pytest.skip("this Streamlit version's AppTest cannot switch st.navigation pages")
    assert not app.exception, [error.message for error in app.exception]
    return app


# --- Comparison Lab builders ------------------------------------------------------------------------


@pytest.mark.parametrize("preset", list(comparison.PRESETS))
def test_presets_compare_two_cases_with_differences(preset):
    cases = list(comparison.PRESETS[preset])
    results = [comparison.steady_result(case) for case in cases]
    table = comparison.comparison_table(cases, results)
    assert len(table) == len(comparison.METRICS)
    assert list(table.columns) == [cases[0].label, cases[1].label, f"{cases[1].label}: change",
                                   f"{cases[1].label}: change %"]
    thrust = [r.performance.thrust / 1000.0 for r in results]
    change = 100.0 * (thrust[1] / thrust[0] - 1.0)
    assert table.loc["Thrust [kN]", f"{cases[1].label}: change %"] == f"{change:+.1f} %"
    line = comparison.explanation(cases[0], cases[1], results[0], results[1])
    assert "the biggest difference is" in line and "because" in line


def test_biggest_difference_picks_the_largest_headline_change():
    cases = list(comparison.PRESETS["Sea level static vs 11 km cruise"])
    results = [comparison.steady_result(case) for case in cases]
    label, _, _, _, change = comparison.biggest_difference(results[0], results[1])
    assert label == "Thrust" and change < -60.0
    two_gas = list(comparison.PRESETS["Cold-air standard vs two-gas model"])
    gas_results = [comparison.steady_result(case) for case in two_gas]
    assert comparison.biggest_difference(*gas_results)[0] == "Fuel mass flow"


def test_explanations_follow_the_inputs_that_differ():
    base = comparison.Case("A", EngineInputs())
    hot = comparison.Case("B", EngineInputs(delta_T_amb=20.0, r_p=16.0), throttle=80)
    assert comparison.differing_inputs(base, hot) == ["delta_T_amb", "r_p", "throttle"]
    line = comparison.explanation(base, hot, comparison.steady_result(base), comparison.steady_result(hot))
    assert "hotter inlet air" in line and "pressure ratio" in line and "throttle" in line
    same = comparison.explanation(base, base, comparison.steady_result(base), comparison.steady_result(base))
    assert "same inputs" in same


def test_overlay_draws_every_case():
    cases = [comparison.Case("A", EngineInputs()), comparison.Case("B", EngineInputs(T4=1600.0)),
             comparison.Case("C", EngineInputs(r_p=20.0))]
    figure = comparison.overlay_ts(cases, [comparison.steady_result(case) for case in cases])
    assert [trace.name for trace in figure.data if trace.showlegend is not False] == ["A", "B", "C"]
    assert len(figure.data) == 2 * len(cases)


def test_comparison_page_shows_a_preset(tmp_path):
    app = open_page("comparison")
    assert any("the biggest difference is thrust" in item.value for item in app.markdown)
    app.radio(key="comparison_choice").set_value("Compressor efficiency 0.85 vs 0.70").run()
    assert not app.exception
    assert any("P5" in item.value for item in app.markdown)


# --- Theory & Assumptions ----------------------------------------------------------------------------------


def test_theory_page_has_every_equation_group_and_the_assumptions():
    app = open_page("theory")
    headers = [header.value for header in app.header]
    for group in ("Diffuser (stations 0 -> 2)", "Compressor (stations 2 -> 3)", "Combustor (stations 3 -> 4)",
                  "Turbine (stations 4 -> 5)", "Nozzle (stations 5 -> 6)", "Static-test TSFC identity",
                  "Spool-up (quasi-steady)", "Modeling assumptions"):
        assert group in headers
    latex = [item.value for item in app.latex]
    assert len(latex) >= 25
    assert any(r"\frac{V_6}{2\,\eta_{th}\,LHV}" in item for item in latex)
    assert any(r"r_{p,opt}" in item for item in latex)
    assumptions = next(item.value for item in app.markdown if item.value.startswith("1. Steady-state"))
    assert assumptions.count("\n") == 11  # all 12 assumptions of SPEC 4.1
    assert any("QUASI-STEADY" in item.value for item in app.info)


# --- Validation page ---------------------------------------------------------------------------------------------


def test_validation_page_runs_the_checks_and_shows_the_textbook_case():
    app = open_page("validation")
    summary = app.dataframe[0].value
    assert list(summary["Status"]) == ["PASS"] * 6 + (["PENDING"] if TEXTBOOK_CASE is None else ["PASS"]) + ["PASS"] * 2
    assert any("8 of 9 checks pass" in item.value or "9 of 9 checks pass" in item.value for item in app.markdown)
    labels = [tab.label for tab in app.tabs]
    assert len(labels) == 9 and labels[0] == "7. Textbook reference case: " + ("PENDING" if TEXTBOOK_CASE is None else "PASS")
    if TEXTBOOK_CASE is not None:
        assert any("Example 10.5" in caption.value for caption in app.caption)
        assert any("not applicable" in caption.value for caption in app.caption)
    assert len(app.get("plotly_chart")) == 2  # Brayton efficiency and optimal pressure ratio
    app.button(key="btn_rerun_checks").click().run()
    assert not app.exception
