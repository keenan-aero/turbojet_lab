"""Tests for the Phase 3 interface: helpers, figures, and the app driven through AppTest."""

import math
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from thermo import EngineInputs, run_cycle
from thermo.dynamics import quasi_steady_inputs
from ui import plots, theme
from ui.operating import inputs_from_dict, inputs_to_dict, operating_inputs, spool_percent
from ui.state import CONTROL_DEFAULTS, FREE_PLAY, INPUT_DEFAULTS

CONTROL_KEYS = FREE_PLAY.keys

APP = str(Path(__file__).resolve().parent.parent / "app.py")
PAGES = ("free_play", "missions", "comparison", "theory", "validation")
TIMEOUT = 60  # s, AppTest run limit


# --- Pure helpers -------------------------------------------------------------------------------


def test_temperature_scale_endpoints_and_clipping():
    assert theme.temperature_color(theme.TEMPERATURE_MIN) == theme.TEMPERATURE_STOPS[0][1]
    assert theme.temperature_color(theme.TEMPERATURE_MAX) == theme.TEMPERATURE_STOPS[-1][1]
    assert theme.temperature_color(50.0) == theme.temperature_color(theme.TEMPERATURE_MIN)
    assert theme.temperature_color(5000.0) == theme.temperature_color(theme.TEMPERATURE_MAX)
    assert theme.temperature_color(math.nan) == theme.INK_MUTED
    assert theme.temperature_color(900.0) == "#eb6834"  # an anchor color is reproduced exactly


def test_temperature_colorscale_spans_zero_to_one():
    scale = theme.temperature_colorscale()
    assert scale[0][0] == 0.0 and scale[-1][0] == 1.0
    assert all(a[0] < b[0] for a, b in zip(scale, scale[1:]))


def test_readable_ink_contrasts_with_background():
    assert theme.readable_ink("#fff4e0") == theme.INK_ON_LIGHT  # white-hot cell gets dark text
    assert theme.readable_ink("#1a1a19") == theme.INK_PRIMARY


def test_ui_defaults_match_engine_inputs():
    defaults = EngineInputs()
    for name, value in INPUT_DEFAULTS.items():
        assert getattr(defaults, name) == value, name


def test_full_throttle_is_the_design_point_and_idle_is_900_k():
    design = EngineInputs()
    assert operating_inputs(design, 100) == design
    idle = operating_inputs(design, 0)
    assert idle.T4 == pytest.approx(900.0)
    assert idle.m_dot_a == pytest.approx(0.4 * design.m_dot_a)
    assert spool_percent(design, 0) == pytest.approx(40.0)


def test_throttle_matches_the_spool_schedule():
    design = EngineInputs(T4=1600.0)
    inputs = operating_inputs(design, 50)
    assert inputs.T4 == pytest.approx(900.0 + 0.5 * 700.0)
    assert inputs == quasi_steady_inputs(design, inputs.T4)


def test_saved_case_round_trip():
    inputs = EngineInputs(r_p=20.0, gas_model="two_gas")
    assert inputs_from_dict(inputs_to_dict(inputs)) == inputs


def test_figures_and_tables_build_for_a_running_engine():
    result = run_cycle(EngineInputs(V0=200.0, altitude=8000.0))
    assert plots.ts_diagram(result).data
    assert plots.pv_diagram(result).data
    table = plots.station_table(result)
    assert list(table["T [K]"]) == [result.stations[key].T for key in ("0", "2", "3", "4", "5", "6")]
    assert plots.component_table(result).loc["compressor", "Work in [kJ/kg]"] == pytest.approx(result.w_c)
    assert plots.style_temperatures(table).to_html()
    assert plots.style_component_table(plots.component_table(result)).to_html()
    assert plots.style_balance_rows(plots.balance_rows(result)).to_html()


def test_figures_survive_an_invalid_point():
    no_thrust = run_cycle(EngineInputs(T4=760.0))  # below the no-thrust T4: P5 <= P0
    assert not no_thrust.valid
    assert plots.ts_diagram(no_thrust).data
    assert plots.station_table(no_thrust).shape == (6, 6)
    uncomputable = run_cycle(EngineInputs(LHV=-1.0))
    assert not plots.finite_result(uncomputable)
    assert plots.ts_diagram(uncomputable) is not None


@pytest.mark.parametrize("inputs", [EngineInputs(), EngineInputs(eta_m=0.92, eta_b=0.9, V0=200.0, gas_model="two_gas")])
def test_energy_flows_close_and_feed_the_sankey(inputs):
    result = run_cycle(inputs)
    flows = plots.energy_flows(result)
    assert abs(flows["residual"]) < 1e-9 * flows["fuel"]
    accounted = flows["jet_kinetic"] + flows["exhaust_heat"] + flows["combustion_loss"] + flows["shaft_loss"]
    assert accounted == pytest.approx(flows["fuel"], rel=1e-12)
    assert flows["turbine_work"] == pytest.approx(flows["compressor_work"] / inputs.eta_m, rel=1e-12)
    sankey = plots.sankey_diagram(result).data[0]
    values = dict(zip([sankey.node.label[i].split(":")[0] for i in sankey.link.target], sankey.link.value))
    assert values["Jet kinetic energy"] == pytest.approx(flows["jet_kinetic"])
    assert values["Back to compressor"] == pytest.approx(flows["compressor_work"])


def test_sankey_is_skipped_when_the_engine_makes_drag():
    drag = run_cycle(EngineInputs(V0=300.0, T4=1000.0, r_p=30.0))
    assert drag.performance.delta_KE_rate < 0.0
    assert plots.sankey_diagram(drag) is None


def test_ideal_engine_sankey_leaves_out_zero_losses():
    sankey = plots.sankey_diagram(run_cycle(EngineInputs(eta_b=1.0, eta_m=1.0))).data[0]
    labels = [label.split(":")[0] for label in sankey.node.label]
    assert "Combustion loss" not in labels and "Shaft loss" not in labels


def test_time_history_figure_has_four_panels():
    from thermo.constants import SCRIPTED_DURATION, SCRIPTED_THROTTLE_SCHEDULE
    from thermo.dynamics import simulate_rk45

    history = simulate_rk45(EngineInputs(), SCRIPTED_THROTTLE_SCHEDULE, SCRIPTED_DURATION)
    figure = plots.time_history_figure(history, SCRIPTED_THROTTLE_SCHEDULE)
    assert len(figure.data) == 5  # thrust, fuel, air, commanded T4, T4
    assert [trace.name for trace in figure.data if trace.showlegend is not False] == ["commanded T4", "T4 (lags the command)"]


def test_static_metrics_say_why_propulsive_efficiency_is_missing():
    rows = dict((label, value) for label, value, _ in plots.performance_summary(run_cycle(EngineInputs())))
    assert rows["Propulsive efficiency"] == "N/A (static test)"
    assert rows["Overall efficiency"] == "0 (static test)"
    flying = dict((label, value) for label, value, _ in plots.performance_summary(run_cycle(EngineInputs(V0=250.0))))
    assert flying["Propulsive efficiency"] != "N/A (static test)"


# --- The app through AppTest --------------------------------------------------------------------


PAGE_TITLES = {
    "free_play": "Free Play",
    "missions": "Missions",
    "comparison": "Comparison Lab",
    "theory": "Theory & Assumptions",
    "validation": "Validation",
}
OLD_HARNESS = "this Streamlit version's AppTest cannot switch st.navigation pages (the app itself is unaffected)"


@pytest.fixture
def app():
    return AppTest.from_file(APP, default_timeout=TIMEOUT).run()


def open_page(app, page):
    """Switch AppTest to a page, skipping if the test harness cannot switch st.navigation pages."""
    app.switch_page(f"ui/pages/{page}.py").run()
    assert not app.exception, [error.message for error in app.exception]
    titles = [title.value for title in app.title]
    if titles == ["Jet Engine Test Cell"]:  # still on the main menu: old AppTest (some older Streamlit versions)
        pytest.skip(OLD_HARNESS)
    assert titles == [PAGE_TITLES[page]]
    return app


def free_play(app):
    return open_page(app, "free_play")


def metric(app, label):
    return next(item.value for item in app.metric if item.label == label)


def test_main_menu_lists_every_mode(app):
    # SPEC Rev 5 (14.2): the first screen is now the level picker, so pick Engineer first;
    # the Engineer home is the original main menu, with the same checks as before.
    app.button(key="pick_engineer").click().run()
    assert not app.exception
    assert [title.value for title in app.title] == ["Jet Engine Test Cell"]
    from ui.levels import ENGINEER_MENU_CARDS  # Phase 10 adds Failure Modes and the Failure Simulator

    assert len(app.subheader) == len(ENGINEER_MENU_CARDS)
    assert set(PAGES) <= set(ENGINEER_MENU_CARDS)


@pytest.mark.parametrize("page", PAGES)
def test_every_page_runs_without_errors(app, page):
    open_page(app, page)


def test_engine_starts_stopped_and_start_shows_the_default_point(app):
    app = free_play(app)
    assert any("ENGINE STOPPED" in item.value for item in app.info)
    assert not app.metric
    app.button(key="btn_start").click().run()
    assert not app.exception
    expected = run_cycle(EngineInputs()).performance
    assert metric(app, "Thrust") == f"{expected.thrust / 1000.0:,.2f} kN"
    assert metric(app, "TSFC") == f"{expected.tsfc_g_per_kN_s:.2f} g/(kN*s)"
    assert any("ALL CLEAR" in item.value for item in app.success)


def test_every_control_change_updates_the_readings(app):
    app = free_play(app)
    app.button(key="btn_start").click().run()
    full = metric(app, "Thrust")
    app.slider(key=CONTROL_KEYS["throttle"]).set_value(50).run()
    half = run_cycle(operating_inputs(EngineInputs(), 50)).performance.thrust / 1000.0
    assert metric(app, "Thrust") == f"{half:,.2f} kN" != full
    app.slider(key=CONTROL_KEYS["V0"]).set_value(250.0).run()
    assert metric(app, "Propulsive efficiency") != "N/A (static test)"


def test_overtemperature_raises_a_critical_warning(app):
    app = free_play(app)
    app.button(key="btn_start").click().run()
    app.slider(key=CONTROL_KEYS["T4"]).set_value(1700.0).run()
    assert any("CRITICAL" in item.value and "overtemperature" in item.value for item in app.error)


def test_no_thrust_operating_point_is_flagged_not_crashed(app):
    app = free_play(app)
    app.button(key="btn_start").click().run()
    app.slider(key=CONTROL_KEYS["throttle"]).set_value(0).run()
    app.slider(key=CONTROL_KEYS["r_p"]).set_value(40.0).run()
    assert not app.exception
    assert any("no thrust" in item.value for item in app.error)


def test_shutdown_and_reset(app):
    app = free_play(app)
    app.button(key="btn_start").click().run()
    app.slider(key=CONTROL_KEYS["r_p"]).set_value(20.0).run()
    app.button(key="btn_shutdown").click().run()
    assert any("ENGINE STOPPED" in item.value for item in app.info)
    app.button(key="btn_reset").click().run()
    assert not app.exception
    for name, default in CONTROL_DEFAULTS.items():
        assert app.session_state[CONTROL_KEYS[name]] == default, name
    assert not app.session_state[FREE_PLAY.running_key]


def test_settings_survive_a_trip_to_another_page(app):
    app = free_play(app)
    app.slider(key=CONTROL_KEYS["r_p"]).set_value(25.0).run()
    open_page(app, "theory")
    open_page(app, "free_play")
    assert app.slider(key=CONTROL_KEYS["r_p"]).value == 25.0


def test_save_as_case_stores_the_setup_in_session_state(app):
    app = free_play(app)
    assert any("Start the engine to save one" in item.value for item in app.caption)
    app.button(key="btn_start").click().run()
    assert any("Press Save as case" in item.value for item in app.caption)
    app.button(key="btn_save_case").click().run()
    app.text_input(key="case_label").input("my baseline").run()
    app.button(key="btn_save_case").click().run()
    cases = app.session_state["saved_cases"]
    assert len(cases) == 2
    assert cases[0]["label"].startswith("Case 1: r_p 12")
    assert cases[1]["label"] == "my baseline"
    assert inputs_from_dict(cases[1]["inputs"]) == EngineInputs()
    open_page(app, "comparison")
    app.radio(key="comparison_choice").set_value("Saved cases from Free Play").run()
    assert "my baseline" in app.multiselect(key="comparison_saved").options
    assert not app.exception
    assert any("same inputs" in item.value for item in app.markdown)  # both saved cases are the defaults


def test_engine_component_is_drawn_running_or_stopped(app):
    app = free_play(app)
    assert len(app.get("component_instance")) == 1  # the two-way engine component (ui/tc_component.py)
    app.button(key="btn_start").click().run()
    assert len(app.get("component_instance")) == 1
    assert not app.exception


def test_start_spools_up_from_idle_and_can_be_paused(app):
    app = free_play(app)
    app.button(key="btn_start").click().run()
    transient = app.session_state[FREE_PLAY.transient_key]
    assert transient.T4_initial == pytest.approx(900.0)
    assert transient.final_throttle == pytest.approx(1.0)
    assert not app.button(key="btn_pause").disabled
    app.button(key="btn_pause").click().run()
    assert app.session_state[FREE_PLAY.transient_key].paused_at is not None
    assert app.button(key="btn_pause").label == "RESUME SPOOL"
    app.button(key="btn_pause").click().run()
    assert app.session_state[FREE_PLAY.transient_key].paused_at is None


def test_throttle_change_mid_spool_starts_from_the_t4_reached(app):
    app = free_play(app)
    app.button(key="btn_start").click().run()
    first = app.session_state[FREE_PLAY.transient_key]
    app.slider(key=CONTROL_KEYS["throttle"]).set_value(50).run()
    second = app.session_state[FREE_PLAY.transient_key]
    assert second is not first and second.final_throttle == pytest.approx(0.5)
    assert 900.0 <= second.T4_initial < 1400.0


def test_run_time_history_plays_the_scripted_run_and_plots_it(app):
    from thermo.constants import SCRIPTED_THROTTLE_SCHEDULE

    app = free_play(app)
    app.button(key="btn_time_history").click().run()
    assert not app.exception
    assert app.session_state[FREE_PLAY.running_key]
    assert app.session_state[FREE_PLAY.transient_key].schedule == tuple(SCRIPTED_THROTTLE_SCHEDULE)
    assert app.slider(key=CONTROL_KEYS["throttle"]).value == 70
    assert any("Time history" in item.value for item in app.subheader)
    assert any("Energy flow" in item.value for item in app.subheader)


def test_shutdown_clears_the_spool_playback(app):
    app = free_play(app)
    app.button(key="btn_start").click().run()
    app.button(key="btn_shutdown").click().run()
    assert app.session_state[FREE_PLAY.transient_key] is None
    assert app.button(key="btn_pause").disabled
