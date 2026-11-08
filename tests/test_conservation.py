"""Mass, energy and second-law validation over random inputs (SPEC 6, items 1 to 4).

The balances are recomputed here from final station states, so they do not rely on
the residual object produced by the code under test.
"""

import pytest

from helpers import MODEL_COMBINATIONS, valid_random_cases
from thermo import EngineInputs, run_cycle
from thermo.constants import S_GEN_TOLERANCE
from thermo.gas import gas_properties

NUMBER_OF_CASES = 250
MACHINE_PRECISION_RELATIVE = 1e-12
ADIABATIC_DEVICES = [
    ("diffuser", "eta_d"),
    ("compressor", "eta_c"),
    ("turbine", "eta_t"),
    ("nozzle", "eta_n"),
]


@pytest.fixture(scope="module", params=MODEL_COMBINATIONS, ids=lambda p: f"{p[0]}-fuel_mass_{p[1]}")
def random_cases(request):
    gas_model, include_fuel_mass = request.param
    return valid_random_cases(NUMBER_OF_CASES, seed=310, gas_model=gas_model, include_fuel_mass=include_fuel_mass)


def test_random_sample_is_large_enough(random_cases):
    assert len(random_cases) >= 200


def test_mass_is_conserved(random_cases):
    for inputs, result in random_cases:
        fuel_added = result.m_dot_f if inputs.include_fuel_mass else 0.0
        expected = result.m_dot_a + fuel_added
        assert abs(result.stations["6"].m_dot - expected) / expected < MACHINE_PRECISION_RELATIVE
        assert abs(result.balances.mass_relative) < MACHINE_PRECISION_RELATIVE


def test_mass_flow_is_constant_within_each_engine_section(random_cases):
    for _, result in random_cases:
        assert result.stations["0"].m_dot == result.stations["2"].m_dot == result.stations["3"].m_dot
        assert result.stations["4"].m_dot == result.stations["5"].m_dot == result.stations["6"].m_dot


def test_whole_engine_energy_balance_closes(random_cases):
    for inputs, result in random_cases:
        gas_cold, gas_hot = gas_properties(inputs.gas_model)
        s0, s6 = result.stations["0"], result.stations["6"]
        shaft_loss = result.m_dot_a * result.w_c * (1.0 / inputs.eta_m - 1.0)
        energy_in = (
            result.m_dot_a * (gas_cold.cp * s0.T + s0.V**2 / 2000.0)
            + result.m_dot_f * inputs.eta_b * inputs.LHV
        )
        energy_out = s6.m_dot * (gas_hot.cp * s6.T + s6.V**2 / 2000.0) + shaft_loss
        assert abs(energy_in - energy_out) / energy_in < MACHINE_PRECISION_RELATIVE
        assert abs(result.balances.energy_relative) < MACHINE_PRECISION_RELATIVE


@pytest.mark.parametrize("gas_model", ["cold_air", "two_gas"])
def test_spec_energy_balance_closes_without_loss_term_at_unit_mechanical_efficiency(gas_model):
    for inputs, result in valid_random_cases(NUMBER_OF_CASES, seed=11, gas_model=gas_model, eta_m=1.0):
        gas_cold, gas_hot = gas_properties(gas_model)
        s0, s6 = result.stations["0"], result.stations["6"]
        energy_in = (
            result.m_dot_a * (gas_cold.cp * s0.T + s0.V**2 / 2000.0)
            + result.m_dot_f * inputs.eta_b * inputs.LHV
        )
        energy_out = s6.m_dot * (gas_hot.cp * s6.T + s6.V**2 / 2000.0)
        assert abs(energy_in - energy_out) / energy_in < MACHINE_PRECISION_RELATIVE


def test_each_component_balances_energy(random_cases):
    tolerance = 1e-9  # kJ/kg air, round-off on enthalpies of order 1e3 kJ/kg
    for inputs, result in random_cases:
        gas_cold, gas_hot = gas_properties(inputs.gas_model)
        cp_c, cp_h = gas_cold.cp, gas_hot.cp
        stations = result.stations
        mass_ratio = stations["6"].m_dot / result.m_dot_a
        h0_total = cp_c * stations["0"].T + stations["0"].V ** 2 / 2000.0

        assert h0_total == pytest.approx(cp_c * stations["2"].T, abs=tolerance)
        assert cp_c * stations["2"].T + result.w_c == pytest.approx(cp_c * stations["3"].T, abs=tolerance)
        assert cp_c * stations["3"].T + result.q_in == pytest.approx(mass_ratio * cp_h * stations["4"].T, abs=tolerance)
        assert mass_ratio * cp_h * stations["4"].T - result.w_t == pytest.approx(
            mass_ratio * cp_h * stations["5"].T, abs=tolerance
        )
        assert cp_h * stations["5"].T == pytest.approx(
            cp_h * stations["6"].T + stations["6"].V ** 2 / 2000.0, abs=tolerance
        )
        assert result.q_in == pytest.approx(result.f * inputs.eta_b * inputs.LHV, abs=tolerance)


def test_turbine_power_equals_compressor_power_over_mechanical_efficiency(random_cases):
    for inputs, result in random_cases:
        performance = result.performance
        assert performance.turbine_power == pytest.approx(
            performance.compressor_power / inputs.eta_m, rel=MACHINE_PRECISION_RELATIVE
        )


def test_residual_object_reports_closed_devices(random_cases):
    for _, result in random_cases:
        balances = result.balances
        for residual in (
            balances.diffuser,
            balances.compressor,
            balances.combustor,
            balances.combustor_heat,
            balances.turbine,
            balances.nozzle,
        ):
            assert abs(residual) < 1e-9
        assert abs(balances.shaft_power) < 1e-7


def test_second_law_holds_for_every_adiabatic_device(random_cases):
    for _, result in random_cases:
        for device, _ in ADIABATIC_DEVICES:
            assert result.components[device].s_gen >= -S_GEN_TOLERANCE
        assert not any(warning.code == "second_law_violation" for warning in result.warnings)


@pytest.mark.parametrize("device, eta_field", ADIABATIC_DEVICES)
@pytest.mark.parametrize("gas_model", ["cold_air", "two_gas"])
def test_entropy_generation_vanishes_at_unit_efficiency(device, eta_field, gas_model):
    overrides = {eta_field: 1.0, "gas_model": gas_model}
    for _, result in valid_random_cases(NUMBER_OF_CASES, seed=42, **overrides):
        assert abs(result.components[device].s_gen) <= S_GEN_TOLERANCE


@pytest.mark.parametrize("device, eta_field", ADIABATIC_DEVICES)
@pytest.mark.parametrize("gas_model", ["cold_air", "two_gas"])
def test_entropy_is_generated_below_unit_efficiency(device, eta_field, gas_model):
    overrides = {eta_field: 0.9, "gas_model": gas_model, "V0": 150.0}
    for _, result in valid_random_cases(NUMBER_OF_CASES, seed=43, **overrides):
        assert result.components[device].s_gen > S_GEN_TOLERANCE


def test_fully_ideal_engine_generates_no_entropy():
    result = run_cycle(
        EngineInputs(V0=200.0, eta_d=1.0, eta_c=1.0, eta_t=1.0, eta_n=1.0, gas_model="two_gas")
    )
    for device, _ in ADIABATIC_DEVICES:
        assert abs(result.components[device].s_gen) <= S_GEN_TOLERANCE
