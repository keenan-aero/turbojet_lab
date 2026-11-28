"""Comparison with closed-form results and limiting behavior (SPEC 6, items 5, 6, 8).

The textbook reference case (item 7) belongs to Phase 2 and needs numbers from the
user, since SPEC Section 6 still holds placeholders for it.
"""

import numpy as np
import pytest
from scipy.optimize import brentq, minimize_scalar

from helpers import MODEL_COMBINATIONS, ideal_inputs, valid_random_cases
from thermo import EngineInputs, run_cycle
from thermo.constants import INPUT_RANGES

K = 1.4
ALTITUDES_FULL_RANGE = [0.0, 5000.0, 11000.0, 15000.0, 20000.0]
OPERATING_POINTS = [
    {"V0": 0.0},
    {"V0": 250.0, "altitude": 8000.0},
    {"V0": 150.0, "gas_model": "two_gas", "r_p": 20.0, "T4": 1600.0},
]
THRUST_ROUND_OFF = 1e-8  # N, allowance when comparing nearly equal thrusts


def thrust(inputs):
    return run_cycle(inputs).performance.thrust


# --- Ideal Brayton efficiency (item 5) ----------------------------------------


@pytest.mark.parametrize("r_p", [2.0, 4.0, 8.0, 12.0, 20.0, 30.0, 40.0])
@pytest.mark.parametrize("T4", [1200.0, 1400.0, 1800.0])
def test_ideal_thermal_efficiency_matches_brayton(r_p, T4):
    result = run_cycle(ideal_inputs(r_p=r_p, T4=T4))
    assert result.valid
    assert result.performance.eta_th == pytest.approx(1.0 - 1.0 / r_p ** ((K - 1.0) / K), rel=1e-12)


def test_ideal_efficiency_is_independent_of_altitude():
    r_p = 15.0
    expected = 1.0 - 1.0 / r_p ** ((K - 1.0) / K)
    for altitude in ALTITUDES_FULL_RANGE:
        assert run_cycle(ideal_inputs(r_p=r_p, altitude=altitude)).performance.eta_th == pytest.approx(
            expected, rel=1e-12
        )


# --- Static-test TSFC identity (SPEC Rev 2) -----------------------------------


@pytest.mark.parametrize("gas_model, include_fuel_mass", MODEL_COMBINATIONS)
def test_static_tsfc_identity(gas_model, include_fuel_mass):
    """At V0 = 0: TSFC = m_dot_f/F = V6/(2*eta_th*LHV), with LHV in J/kg.

    Exact because F = m_e*V6 and eta_th = 0.5*m_e*V6^2/(m_dot_f*LHV), where m_e is
    the exit mass flow, (1 + f)*m_dot_a or m_dot_a, which cancels.
    """
    cases = valid_random_cases(200, seed=17, V0=0.0, gas_model=gas_model, include_fuel_mass=include_fuel_mass)
    for inputs, result in cases:
        performance = result.performance
        tsfc_si = performance.tsfc_kg_per_N_h / 3600.0  # [kg/(N*h)] to [kg/(N*s)]
        identity = result.stations["6"].V / (2.0 * performance.eta_th * inputs.LHV * 1000.0)  # LHV [kJ/kg] to [J/kg]
        assert tsfc_si == pytest.approx(identity, rel=1e-12)


def test_static_tsfc_identity_does_not_hold_in_flight():
    """The identity needs V0 = 0; in flight the ram drag m_dot_a*V0 breaks it."""
    result = run_cycle(EngineInputs(V0=200.0))
    performance = result.performance
    identity = result.stations["6"].V / (2.0 * performance.eta_th * 43000.0 * 1000.0)
    assert performance.tsfc_kg_per_N_h / 3600.0 > 1.1 * identity


# --- Optimal pressure ratio (item 6) ------------------------------------------


@pytest.mark.parametrize("T4", [1000.0, 1200.0, 1400.0, 1600.0, 1800.0])
@pytest.mark.parametrize("altitude", [0.0, 11000.0])
def test_numerical_optimum_pressure_ratio_matches_analytical(T4, altitude):
    T2 = run_cycle(ideal_inputs(altitude=altitude)).stations["2"].T
    analytical = (T4 / T2) ** (K / (2.0 * (K - 1.0)))
    solution = minimize_scalar(
        lambda r_p: -run_cycle(ideal_inputs(r_p=r_p, T4=T4, altitude=altitude)).performance.specific_thrust,
        bounds=(1.5, 100.0),
        method="bounded",
        options={"xatol": 1e-6},
    )
    assert solution.success
    assert solution.x == pytest.approx(analytical, rel=1e-4)


# --- Limiting behavior (item 8) -----------------------------------------------


@pytest.mark.parametrize("gas_model", ["cold_air", "two_gas"])
def test_thrust_vanishes_as_t4_approaches_zero_nozzle_pressure_ratio(gas_model):
    """Static thrust goes to zero at the T4 where the turbine exit reaches ambient pressure."""

    def nozzle_margin(T4):
        result = run_cycle(EngineInputs(T4=T4, gas_model=gas_model))
        return result.stations["5"].P - result.stations["0"].P

    critical_T4 = brentq(nozzle_margin, 600.0, 1400.0, xtol=1e-11)
    full_thrust = thrust(EngineInputs(gas_model=gas_model))
    thrust_near_limit = [
        thrust(EngineInputs(T4=critical_T4 + margin, gas_model=gas_model)) for margin in (1.0, 1e-2, 1e-4, 1e-6)
    ]
    assert all(later < earlier for earlier, later in zip(thrust_near_limit, thrust_near_limit[1:]))
    assert 0.0 <= thrust_near_limit[-1] < 1e-3 * full_thrust
    assert thrust(EngineInputs(T4=critical_T4 - 1.0, gas_model=gas_model)) == 0.0


@pytest.mark.parametrize("eta_field", ["eta_d", "eta_c", "eta_t", "eta_n", "eta_m"])
@pytest.mark.parametrize("point", OPERATING_POINTS)
def test_higher_efficiency_never_reduces_thrust(eta_field, point):
    low, high = INPUT_RANGES[eta_field]
    thrusts = [thrust(EngineInputs(**{**point, eta_field: eta})) for eta in np.linspace(low, high, 13)]
    assert np.all(np.diff(thrusts) >= -THRUST_ROUND_OFF)
    assert thrusts[-1] >= thrusts[0]


def test_higher_combustion_efficiency_lowers_thrust_slightly_with_fuel_mass():
    """At fixed T4, less fuel is burned, so less mass leaves through the turbine and nozzle."""
    thrusts = [thrust(EngineInputs(eta_b=eta)) for eta in np.linspace(0.8, 1.0, 9)]
    assert np.all(np.diff(thrusts) < 0.0)
    assert thrusts[0] / thrusts[-1] - 1.0 < 0.02


def test_higher_combustion_efficiency_lowers_fuel_flow():
    fuel_flows = [run_cycle(EngineInputs(eta_b=eta)).m_dot_f for eta in np.linspace(0.8, 1.0, 9)]
    assert np.all(np.diff(fuel_flows) < 0.0)


def test_combustion_efficiency_does_not_affect_thrust_without_fuel_mass():
    assert thrust(EngineInputs(eta_b=0.8, include_fuel_mass=False)) == pytest.approx(
        thrust(EngineInputs(eta_b=1.0, include_fuel_mass=False)), rel=1e-12
    )


@pytest.mark.parametrize("V0", [0.0, 250.0])
def test_thrust_falls_with_altitude_when_air_flow_follows_density(V0):
    thrusts = [
        thrust(EngineInputs(altitude=altitude, V0=V0, scale_mass_flow_with_density=True))
        for altitude in ALTITUDES_FULL_RANGE
    ]
    assert np.all(np.diff(thrusts) < 0.0)


@pytest.mark.parametrize("V0", [0.0, 250.0])
def test_thrust_at_fixed_air_flow_rises_to_tropopause_then_stays_flat(V0):
    """With m_dot_a fixed, P0 enters only through ratios, so only T0 changes thrust."""
    thrusts = [thrust(EngineInputs(altitude=altitude, V0=V0)) for altitude in ALTITUDES_FULL_RANGE]
    assert thrusts[0] < thrusts[1] < thrusts[2]
    assert thrusts[3] == pytest.approx(thrusts[2], rel=1e-12)
    assert thrusts[4] == pytest.approx(thrusts[2], rel=1e-12)


def test_hot_day_reduces_thrust_at_fixed_t4():
    assert thrust(EngineInputs(delta_T_amb=30.0)) < thrust(EngineInputs()) < thrust(EngineInputs(delta_T_amb=-30.0))


def test_thrust_is_proportional_to_air_flow():
    assert thrust(EngineInputs(m_dot_a=100.0)) == pytest.approx(2.0 * thrust(EngineInputs(m_dot_a=50.0)))


def test_increasing_t4_increases_thrust():
    thrusts = [thrust(EngineInputs(T4=T4)) for T4 in np.linspace(1000.0, 2000.0, 11)]
    assert np.all(np.diff(thrusts) > 0.0)


def test_specific_thrust_has_an_interior_maximum_in_pressure_ratio():
    thrusts = [run_cycle(ideal_inputs(r_p=r_p)).performance.specific_thrust for r_p in np.linspace(2.0, 40.0, 39)]
    peak = int(np.argmax(thrusts))
    assert 0 < peak < 38
