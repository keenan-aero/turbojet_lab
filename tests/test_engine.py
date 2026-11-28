"""Tests for run_cycle, its performance metrics, invalid-input handling and spool-up."""

import ast
import dataclasses
import math
from pathlib import Path

import numpy as np
import pytest

from thermo import EngineInputs, run_cycle
from thermo.constants import SCRIPTED_DURATION, SCRIPTED_THROTTLE_SCHEDULE, T4_IDLE
from thermo.dynamics import (
    clip_tau,
    commanded_T4,
    quasi_steady_inputs,
    simulate_fixed_step,
    simulate_rk45,
    solver_convergence,
    spool_fraction,
    step_T4,
    throttle_at,
)

THERMO_DIRECTORY = Path(__file__).resolve().parent.parent / "thermo"
STEP_SCHEDULE = ((0.0, 0.0), (2.0, 1.0))


def warning_codes(result):
    return [warning.code for warning in result.warnings]


# --- Module boundaries --------------------------------------------------------


def test_thermo_package_imports_no_gui_or_game_code():
    forbidden = {"streamlit", "plotly", "ui", "game"}
    for path in THERMO_DIRECTORY.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            else:
                continue
            assert not {name.split(".")[0] for name in modules} & forbidden, path.name


# --- Default operating point --------------------------------------------------


def test_defaults_match_the_spec_table():
    inputs = EngineInputs()
    expected = {
        "altitude": 0.0,
        "delta_T_amb": 0.0,
        "V0": 0.0,
        "m_dot_a": 50.0,
        "r_p": 12.0,
        "T4": 1400.0,
        "eta_d": 0.95,
        "eta_c": 0.85,
        "eta_b": 0.99,
        "dp_b_frac": 0.0,
        "eta_t": 0.88,
        "eta_m": 1.0,
        "eta_n": 0.95,
        "LHV": 43000.0,
        "gas_model": "cold_air",
        "include_fuel_mass": True,
    }
    for name, value in expected.items():
        assert getattr(inputs, name) == value, name


def test_default_cycle_is_valid_and_has_expected_trends():
    result = run_cycle(EngineInputs())
    assert result.valid
    assert result.warnings == []
    stations = result.stations
    assert stations["2"].T == stations["0"].T
    assert stations["3"].T > stations["2"].T
    assert stations["4"].T > stations["3"].T
    assert stations["5"].T < stations["4"].T
    assert stations["6"].T < stations["5"].T
    assert stations["3"].P == pytest.approx(12.0 * stations["2"].P)
    assert stations["5"].P > stations["0"].P
    assert stations["6"].P == stations["0"].P
    assert result.performance.thrust > 0.0


def test_default_cycle_matches_hand_chain():
    """Recompute the default cycle line by line from the SPEC 4.5 equations."""
    T0, P0 = 288.15, 101.325
    k, cp = 1.4, 1.005
    T2, P2 = T0, P0
    T3 = T2 + (T2 * 12.0 ** ((k - 1.0) / k) - T2) / 0.85
    P3 = 12.0 * P2
    w_c = cp * (T3 - T2)
    f = (cp * 1400.0 - cp * T3) / (0.99 * 43000.0 - cp * 1400.0)
    T5 = 1400.0 - w_c / ((1.0 + f) * cp)
    T5s = 1400.0 - (1400.0 - T5) / 0.88
    P5 = P3 * (T5s / 1400.0) ** (k / (k - 1.0))
    T6s = T5 * (P0 / P5) ** ((k - 1.0) / k)
    T6 = T5 - 0.95 * (T5 - T6s)
    V6 = math.sqrt(2.0 * cp * 1000.0 * (T5 - T6))
    thrust = 50.0 * ((1.0 + f) * V6)

    result = run_cycle(EngineInputs())
    assert result.f == pytest.approx(f, rel=1e-12)
    assert result.stations["5"].P == pytest.approx(P5, rel=1e-12)
    assert result.stations["6"].T == pytest.approx(T6, rel=1e-12)
    assert result.stations["6"].V == pytest.approx(V6, rel=1e-12)
    assert result.performance.thrust == pytest.approx(thrust, rel=1e-12)


def test_run_cycle_is_pure():
    inputs = EngineInputs(V0=200.0, altitude=8000.0)
    copy = dataclasses.replace(inputs)
    first = run_cycle(inputs)
    second = run_cycle(inputs)
    assert inputs == copy
    assert first.stations == second.stations
    assert first.performance == second.performance
    assert first.balances == second.balances
    with pytest.raises(dataclasses.FrozenInstanceError):
        inputs.T4 = 1000.0


def test_station_mass_flows_and_velocities():
    result = run_cycle(EngineInputs(V0=200.0))
    for key in ("0", "2", "3"):
        assert result.stations[key].m_dot == 50.0
    for key in ("4", "5", "6"):
        assert result.stations[key].m_dot == pytest.approx(50.0 * (1.0 + result.f))
    assert result.stations["0"].V == 200.0
    for key in ("2", "3", "4", "5"):
        assert result.stations[key].V == 0.0
    assert result.stations["6"].V > 200.0


def test_station_specific_volumes():
    for model in ("cold_air", "two_gas"):
        result = run_cycle(EngineInputs(gas_model=model))
        for station in result.stations.values():
            assert station.v == pytest.approx(0.287 * station.T / station.P)


# --- Performance --------------------------------------------------------------


def test_propulsive_efficiency_is_undefined_when_static():
    performance = run_cycle(EngineInputs(V0=0.0)).performance
    assert performance.eta_p is None
    assert performance.eta_o == 0.0
    assert performance.eta_th > 0.0


def test_flight_performance_formulas():
    result = run_cycle(EngineInputs(V0=250.0, altitude=11000.0))
    performance = result.performance
    V6 = result.stations["6"].V
    m_a, m_f = result.m_dot_a, result.m_dot_f
    thrust = m_a * ((1.0 + result.f) * V6 - 250.0)
    delta_KE = 0.5 * ((m_a + m_f) * V6**2 - m_a * 250.0**2) / 1000.0
    assert performance.thrust == pytest.approx(thrust)
    assert performance.specific_thrust == pytest.approx(thrust / m_a)
    assert performance.delta_KE_rate == pytest.approx(delta_KE)
    assert performance.eta_th == pytest.approx(delta_KE / (m_f * 43000.0))
    assert performance.eta_p == pytest.approx(thrust * 250.0 / 1000.0 / delta_KE)
    assert performance.eta_o == pytest.approx(thrust * 250.0 / 1000.0 / (m_f * 43000.0))
    assert performance.eta_o == pytest.approx(performance.eta_th * performance.eta_p)


def test_tsfc_units():
    result = run_cycle(EngineInputs())
    performance = result.performance
    per_second = result.m_dot_f / performance.thrust
    assert performance.tsfc_kg_per_N_h == pytest.approx(per_second * 3600.0)
    assert performance.tsfc_g_per_kN_s == pytest.approx(per_second * 1.0e6)


def test_powers_and_heat_rate():
    result = run_cycle(EngineInputs(eta_m=0.95))
    performance = result.performance
    assert performance.compressor_power == pytest.approx(50.0 * result.w_c)
    assert performance.turbine_power == pytest.approx(performance.compressor_power / 0.95)
    assert performance.heat_input_rate == pytest.approx(result.m_dot_f * 0.99 * 43000.0)
    assert result.components["combustor"].heat_rate == pytest.approx(performance.heat_input_rate)


def test_component_summary_contents():
    result = run_cycle(EngineInputs(V0=200.0, dp_b_frac=0.04))
    components = result.components
    assert components["compressor"].work == result.w_c
    assert components["turbine"].work == result.w_t
    assert components["combustor"].heat == result.q_in
    assert components["combustor"].s_gen is None
    assert components["diffuser"].efficiency == 0.95
    for name in ("diffuser", "compressor", "turbine", "nozzle"):
        assert components[name].s_gen > 0.0


# --- Model options ------------------------------------------------------------


def test_excluding_fuel_mass_makes_hot_section_flow_equal_air_flow():
    result = run_cycle(EngineInputs(include_fuel_mass=False))
    assert result.m_dot_out == 50.0
    assert result.stations["6"].m_dot == 50.0
    assert result.f > 0.0
    assert result.performance.thrust == pytest.approx(50.0 * result.stations["6"].V)


def test_two_gas_model_uses_hot_properties_downstream_of_combustor():
    result = run_cycle(EngineInputs(gas_model="two_gas"))
    T5, T6, V6 = result.stations["5"].T, result.stations["6"].T, result.stations["6"].V
    assert V6 == pytest.approx(math.sqrt(2.0 * 1.148 * 1000.0 * (T5 - T6)))
    assert result.w_c == pytest.approx(1.005 * (result.stations["3"].T - result.stations["2"].T))
    assert result.w_t == pytest.approx((1.0 + result.f) * 1.148 * (1400.0 - T5))


def test_combustor_pressure_loss():
    result = run_cycle(EngineInputs(dp_b_frac=0.05))
    assert result.stations["4"].P == pytest.approx(0.95 * result.stations["3"].P)


def test_density_scaling_is_off_by_default():
    result = run_cycle(EngineInputs(altitude=11000.0))
    assert result.m_dot_a == 50.0


def test_density_scaling_reduces_air_flow_at_altitude():
    result = run_cycle(EngineInputs(altitude=11000.0, scale_mass_flow_with_density=True))
    T0, P0 = result.stations["0"].T, result.stations["0"].P
    assert result.m_dot_a == pytest.approx(50.0 * (P0 / 101.325) * (288.15 / T0))
    assert result.m_dot_a < 50.0


# --- Process paths and ideal points -------------------------------------------


@pytest.mark.parametrize("model", ["cold_air", "two_gas"])
def test_paths_connect_the_stations(model):
    result = run_cycle(EngineInputs(V0=200.0, gas_model=model, dp_b_frac=0.03))
    connections = [
        ("diffuser", "0", "2"),
        ("compressor", "2", "3"),
        ("combustor", "3", "4"),
        ("turbine", "4", "5"),
        ("nozzle", "5", "6"),
    ]
    for name, inlet, outlet in connections:
        path = result.paths[name]
        assert len(path.T) > 2
        assert path.T[0] == pytest.approx(result.stations[inlet].T)
        assert path.P[0] == pytest.approx(result.stations[inlet].P)
        assert path.s[0] == pytest.approx(result.stations[inlet].s)
        assert path.T[-1] == pytest.approx(result.stations[outlet].T)
        assert path.P[-1] == pytest.approx(result.stations[outlet].P)
        assert path.s[-1] == pytest.approx(result.stations[outlet].s)
        assert path.v[-1] == pytest.approx(result.stations[outlet].v)


def test_compressor_path_is_a_curve_not_a_straight_line():
    path = run_cycle(EngineInputs()).paths["compressor"]
    midpoint = len(path.T) // 2
    straight_line_T = np.interp(path.s[midpoint], [path.s[0], path.s[-1]], [path.T[0], path.T[-1]])
    assert abs(path.T[midpoint] - straight_line_T) > 1.0


@pytest.mark.parametrize("model", ["cold_air", "two_gas"])
def test_ideal_points_lie_on_isentropes(model):
    result = run_cycle(EngineInputs(V0=200.0, gas_model=model))
    assert result.ideal_points["3s"].s == pytest.approx(result.stations["2"].s, abs=1e-12)
    assert result.ideal_points["5s"].s == pytest.approx(result.stations["4"].s, abs=1e-12)
    assert result.ideal_points["6s"].s == pytest.approx(result.stations["5"].s, abs=1e-12)
    assert result.ideal_points["3s"].P == result.stations["3"].P
    assert result.ideal_points["5s"].P == result.stations["5"].P
    assert result.ideal_points["6s"].P == result.stations["6"].P


def test_cold_air_entropy_matches_the_ambient_referenced_formula():
    result = run_cycle(EngineInputs(V0=200.0, altitude=5000.0))
    T0, P0 = result.stations["0"].T, result.stations["0"].P
    R_s = 1.005 * 0.4 / 1.4
    for station in result.stations.values():
        expected = 1.005 * math.log(station.T / T0) - R_s * math.log(station.P / P0)
        assert station.s == pytest.approx(expected, abs=1e-12)


def test_two_gas_entropy_is_continuous_at_the_combustor_inlet():
    result = run_cycle(EngineInputs(gas_model="two_gas"))
    assert result.paths["combustor"].s[0] == pytest.approx(result.stations["3"].s)
    assert result.paths["compressor"].s[-1] == pytest.approx(result.stations["3"].s)


# --- Warnings through run_cycle ----------------------------------------------


def test_overtemperature_is_critical_but_still_physical():
    result = run_cycle(EngineInputs(T4=1700.0))
    assert "turbine_overtemperature" in warning_codes(result)
    assert result.valid


def test_near_limit_caution():
    assert "turbine_near_limit" in warning_codes(run_cycle(EngineInputs(T4=1620.0)))


def test_high_compressor_discharge_temperature():
    assert "compressor_discharge_hot" in warning_codes(run_cycle(EngineInputs(r_p=40.0, T4=1600.0)))


def test_rich_mixture_is_invalid():
    result = run_cycle(EngineInputs(LHV=20000.0, T4=1900.0, r_p=2.0))
    assert result.f > 0.068
    assert "fuel_air_above_stoichiometric" in warning_codes(result)
    assert not result.valid


def test_out_of_range_input_gets_a_caution_and_still_computes():
    result = run_cycle(EngineInputs(r_p=50.0))
    assert "input_out_of_range" in warning_codes(result)
    assert math.isfinite(result.performance.thrust)


def test_custom_blade_limit_is_used():
    assert "turbine_overtemperature" in warning_codes(run_cycle(EngineInputs(T4=1500.0, T_blade_limit=1450.0)))


def test_engine_with_no_nozzle_pressure_ratio_does_not_crash():
    result = run_cycle(EngineInputs(r_p=40.0, T4=800.0, eta_t=0.6))
    assert not result.valid
    codes = warning_codes(result)
    assert "no_nozzle_pressure_ratio" in codes
    assert "combustor_removes_heat" in codes
    assert "second_law_violation" not in codes
    assert result.stations["6"].V == 0.0
    assert result.performance.thrust == 0.0
    assert result.performance.tsfc_kg_per_N_h is None
    assert result.components["nozzle"].s_gen is None
    assert len(result.paths["nozzle"].T) == 0
    assert result.balances.energy_relative == pytest.approx(0.0, abs=1e-12)


def test_no_jet_at_flight_speed_is_drag():
    result = run_cycle(EngineInputs(r_p=40.0, T4=800.0, V0=250.0))
    assert "negative_thrust" in warning_codes(result)
    assert result.performance.thrust == pytest.approx(-50.0 * 250.0)


@pytest.mark.parametrize(
    "changes",
    [
        {"eta_c": 0.0},
        {"eta_t": -0.1},
        {"eta_m": 0.0},
        {"eta_b": 0.0},
        {"eta_d": 0.0},
        {"eta_n": 0.0},
        {"r_p": 0.0},
        {"T4": -10.0},
        {"m_dot_a": 0.0},
        {"V0": -1.0},
        {"LHV": 0.0},
        {"LHV": 1000.0},
        {"dp_b_frac": 1.0},
        {"delta_T_amb": -500.0},
        {"T4": math.nan},
        {"altitude": math.inf},
        {"r_p": None},
        {"gas_model": "steam"},
    ],
)
def test_uncomputable_inputs_return_warnings_instead_of_raising(changes):
    result = run_cycle(EngineInputs(**changes))
    assert not result.valid
    assert result.warnings
    assert all(warning.severity == "critical" for warning in result.warnings)
    assert math.isnan(result.performance.thrust)
    assert result.performance.eta_p is None
    assert len(result.paths["turbine"].T) == 0


# --- Quasi-steady spool-up (SPEC 5) -------------------------------------------


def test_throttle_maps_linearly_to_commanded_t4():
    assert commanded_T4(0.0, 1400.0) == T4_IDLE
    assert commanded_T4(1.0, 1400.0) == 1400.0
    assert commanded_T4(0.5, 1400.0) == pytest.approx(1150.0)
    assert commanded_T4(1.5, 1400.0) == 1400.0
    assert commanded_T4(-0.5, 1400.0) == T4_IDLE


def test_spool_fraction_formula_and_clipping():
    assert spool_fraction(900.0, 1400.0) == pytest.approx(0.4)
    assert spool_fraction(1400.0, 1400.0) == pytest.approx(1.0)
    assert spool_fraction(1150.0, 1400.0) == pytest.approx(0.7)
    assert spool_fraction(500.0, 1400.0) == 0.4
    assert spool_fraction(2000.0, 1400.0) == 1.0


def test_max_t4_at_or_below_idle_has_no_spool_range():
    assert commanded_T4(0.5, 850.0) == 850.0
    assert spool_fraction(850.0, 850.0) == 1.0
    assert spool_fraction(900.0, 900.0) == 1.0
    history = simulate_fixed_step(EngineInputs(T4=850.0, r_p=4.0), STEP_SCHEDULE, 4.0)
    assert np.allclose(history.T4, 850.0)
    assert np.allclose(history.m_dot_a, 50.0)


def test_tau_is_limited_to_adjustable_range():
    assert clip_tau(0.1) == 0.5
    assert clip_tau(10.0) == 5.0
    assert clip_tau(2.0) == 2.0


def test_quasi_steady_inputs_change_only_t4_and_air_flow():
    design = EngineInputs(r_p=15.0, V0=100.0)
    state = quasi_steady_inputs(design, 1150.0)
    assert state.T4 == 1150.0
    assert state.m_dot_a == pytest.approx(0.7 * 50.0)
    assert dataclasses.replace(state, T4=design.T4, m_dot_a=design.m_dot_a) == design


def test_throttle_schedule_holds_each_setting():
    assert throttle_at(0.0, SCRIPTED_THROTTLE_SCHEDULE) == 0.0
    assert throttle_at(1.99, SCRIPTED_THROTTLE_SCHEDULE) == 0.0
    assert throttle_at(2.0, SCRIPTED_THROTTLE_SCHEDULE) == 1.0
    assert throttle_at(15.0, SCRIPTED_THROTTLE_SCHEDULE) == 0.7


def test_fixed_step_matches_exact_lag():
    assert step_T4(900.0, 1400.0, 2.0, 2.0) == pytest.approx(1400.0 - 500.0 * math.exp(-1.0))


def test_fixed_step_is_stable_for_a_very_long_frame():
    assert step_T4(900.0, 1400.0, 1000.0, 0.5) == pytest.approx(1400.0)


def test_rk45_matches_analytical_step_response():
    tau = 2.0
    history = simulate_rk45(EngineInputs(), STEP_SCHEDULE, 12.0, tau=tau)
    expected = np.where(
        history.t < 2.0, 900.0, 1400.0 - 500.0 * np.exp(-(history.t - 2.0) / tau)
    )
    assert np.max(np.abs(history.T4 - expected) / expected) < 1e-6


def test_scripted_sequence_spools_up_and_settles_at_cruise():
    design = EngineInputs()
    history = simulate_rk45(design, SCRIPTED_THROTTLE_SCHEDULE, SCRIPTED_DURATION)
    assert history.valid.all()
    assert history.T4[0] == pytest.approx(900.0)
    assert history.m_dot_a[0] == pytest.approx(0.4 * 50.0)
    assert history.T4.max() <= 1400.0 + 1e-6
    # Exact lag solution: 10 s at maximum throttle, then 10 s at cruise, with tau = 2 s.
    cruise_T4 = 900.0 + 0.7 * 500.0
    T4_end_of_max = 1400.0 - 500.0 * math.exp(-5.0)
    T4_final = cruise_T4 + (T4_end_of_max - cruise_T4) * math.exp(-5.0)
    assert history.T4[-1] == pytest.approx(T4_final, rel=1e-6)
    settled_at_max = history.thrust[np.searchsorted(history.t, 11.9)]
    assert settled_at_max > history.thrust[0]
    assert settled_at_max > history.thrust[-1] > history.thrust[0]


def test_quasi_steady_history_equals_steady_cycle_at_each_sample():
    design = EngineInputs()
    history = simulate_fixed_step(design, STEP_SCHEDULE, 6.0)
    index = 80
    steady = run_cycle(quasi_steady_inputs(design, history.T4[index]))
    assert history.thrust[index] == steady.performance.thrust
    assert history.m_dot_f[index] == steady.m_dot_f


@pytest.mark.parametrize("tau", [0.5, 2.0, 5.0])
def test_time_histories_agree_when_numerics_are_halved(tau):
    differences = solver_convergence(
        EngineInputs(), SCRIPTED_THROTTLE_SCHEDULE, SCRIPTED_DURATION, tau=tau
    )
    assert differences["rk45_tolerance_halved"] < 1e-3
    assert differences["fixed_step_halved"] < 1e-3
    assert differences["rk45_vs_fixed_step"] < 1e-3


def test_rk45_can_start_from_a_given_t4():
    """A new throttle command mid-transient starts from the T4 already reached."""
    tau = 2.0
    history = simulate_rk45(EngineInputs(), ((0.0, 1.0),), 10.0, tau=tau, T4_initial=1100.0)
    expected = 1400.0 + (1100.0 - 1400.0) * np.exp(-history.t / tau)
    assert history.T4[0] == pytest.approx(1100.0)
    assert np.max(np.abs(history.T4 - expected) / expected) < 1e-6
