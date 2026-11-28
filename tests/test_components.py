"""Unit tests for the atmosphere, gas relations, devices and warning table.

Expected values are written out from the SPEC equations rather than taken from the
functions under test.
"""

import math

import numpy as np
import pytest

from thermo.atmosphere import (
    altitude_for_pressure,
    ambient_conditions,
    density_scaled_mass_flow,
    isa_pressure,
    isa_temperature,
)
from thermo.checks import check_operating_limits
from thermo.components import combustor, compressor, diffuser, nozzle, turbine
from thermo.gas import (
    COLD_AIR,
    HOT_GAS,
    entropy_change,
    gas_properties,
    heating_path,
    isentropic_pressure_ratio,
    isentropic_temperature_ratio,
    polytropic_path,
    specific_volume,
)

LHV = 43000.0


# --- Atmosphere ---------------------------------------------------------------


def test_isa_sea_level():
    assert isa_temperature(0.0) == pytest.approx(288.15)
    assert isa_pressure(0.0) == pytest.approx(101.325)


def test_isa_troposphere_value():
    temperature = 288.15 - 0.0065 * 5000.0
    assert isa_temperature(5000.0) == pytest.approx(temperature)
    assert isa_pressure(5000.0) == pytest.approx(101.325 * (temperature / 288.15) ** 5.2559)


def test_isa_stratosphere_value():
    assert isa_temperature(15000.0) == pytest.approx(216.65)
    assert isa_pressure(15000.0) == pytest.approx(22.632 * math.exp(-4000.0 / 6341.6))


def test_isa_is_continuous_at_tropopause():
    assert isa_temperature(11000.0) == pytest.approx(isa_temperature(11000.001), abs=1e-3)
    assert isa_pressure(11000.0) == pytest.approx(isa_pressure(11000.001), abs=2e-3)


def test_temperature_offset_does_not_change_pressure():
    T_standard, P_standard = ambient_conditions(3000.0, 0.0)
    T_hot, P_hot = ambient_conditions(3000.0, 25.0)
    assert T_hot == pytest.approx(T_standard + 25.0)
    assert P_hot == P_standard


def test_density_scaled_mass_flow():
    assert density_scaled_mass_flow(50.0, 288.15, 101.325) == pytest.approx(50.0)
    T0, P0 = ambient_conditions(11000.0)
    expected_ratio = (P0 / 101.325) * (288.15 / T0)
    assert density_scaled_mass_flow(50.0, T0, P0) == pytest.approx(50.0 * expected_ratio)


@pytest.mark.parametrize("altitude", [-500.0, 0.0, 3000.0, 10999.0, 11000.0, 11001.0, 15000.0, 20000.0])
def test_altitude_for_pressure_inverts_the_isa(altitude):
    assert altitude_for_pressure(isa_pressure(altitude)) == pytest.approx(altitude, abs=1e-6)


def test_altitude_for_pressure_values():
    # Troposphere: P = 50 kPa -> T = 288.15*(50/101.325)^(1/5.2559), h = (288.15 - T)/0.0065.
    temperature = 288.15 * (50.0 / 101.325) ** (1.0 / 5.2559)
    assert altitude_for_pressure(50.0) == pytest.approx((288.15 - temperature) / 0.0065)
    # Stratosphere: P = 10 kPa -> h = 11000 - 6341.6*ln(10/22.632).
    assert altitude_for_pressure(10.0) == pytest.approx(11000.0 - 6341.6 * math.log(10.0 / 22.632))


def test_altitude_for_non_positive_pressure_is_nan():
    assert math.isnan(altitude_for_pressure(0.0))
    assert math.isnan(altitude_for_pressure(-1.0))


# --- Gas relations ------------------------------------------------------------


def test_gas_model_selection():
    assert gas_properties("cold_air") == (COLD_AIR, COLD_AIR)
    assert gas_properties("two_gas") == (COLD_AIR, HOT_GAS)


def test_entropy_gas_constant_is_consistent_with_cp_and_k():
    assert COLD_AIR.R_s == pytest.approx(1.005 * 0.4 / 1.4)
    assert HOT_GAS.R_s == pytest.approx(1.148 * 0.333 / 1.333)


@pytest.mark.parametrize("gas", [COLD_AIR, HOT_GAS])
def test_isentropic_relations_are_inverse(gas):
    assert isentropic_pressure_ratio(isentropic_temperature_ratio(7.5, gas), gas) == pytest.approx(7.5)


@pytest.mark.parametrize("gas", [COLD_AIR, HOT_GAS])
def test_isentropic_process_has_zero_entropy_change(gas):
    T2 = 300.0 * isentropic_temperature_ratio(12.0, gas)
    assert entropy_change(300.0, 100.0, T2, 1200.0, gas) == pytest.approx(0.0, abs=1e-13)


def test_entropy_change_value():
    expected = 1.005 * math.log(600.0 / 300.0) - (1.005 * 0.4 / 1.4) * math.log(300.0 / 100.0)
    assert entropy_change(300.0, 100.0, 600.0, 300.0, COLD_AIR) == pytest.approx(expected)


def test_non_physical_states_give_nan_not_an_exception():
    assert math.isnan(entropy_change(-1.0, 100.0, 300.0, 100.0, COLD_AIR))
    assert math.isnan(entropy_change(300.0, 100.0, 300.0, 0.0, COLD_AIR))
    assert math.isnan(specific_volume(300.0, 0.0, 0.287))


def test_specific_volume_value():
    assert specific_volume(300.0, 100.0, 0.287) == pytest.approx(0.287 * 300.0 / 100.0)


def test_polytropic_path_hits_endpoints_with_geometric_pressure():
    path = polytropic_path(300.0, 100.0, 700.0, 1200.0, 0.1, COLD_AIR, 25)
    assert len(path.T) == 25
    assert path.T[0] == pytest.approx(300.0)
    assert path.T[-1] == pytest.approx(700.0)
    assert path.P[-1] == pytest.approx(1200.0)
    assert path.s[0] == pytest.approx(0.1)
    ratios = path.P[1:] / path.P[:-1]
    assert np.allclose(ratios, ratios[0])


def test_polytropic_path_handles_no_pressure_change():
    path = polytropic_path(288.15, 101.325, 288.15, 101.325, 0.0, COLD_AIR, 10)
    assert np.allclose(path.T, 288.15)
    assert np.allclose(path.s, 0.0)


def test_paths_are_empty_for_non_physical_endpoints():
    assert len(polytropic_path(300.0, 100.0, -5.0, 200.0, 0.0, COLD_AIR, 10).T) == 0
    assert len(heating_path(300.0, 0.0, 900.0, 100.0, 0.0, COLD_AIR, 10).T) == 0


def test_heating_path_uses_linear_pressure_drop():
    path = heating_path(600.0, 1000.0, 1400.0, 950.0, 0.2, HOT_GAS, 11)
    assert path.P[5] == pytest.approx(975.0)
    assert path.T[5] == pytest.approx(1000.0)
    assert np.all(np.diff(path.s) > 0.0)


# --- Diffuser -----------------------------------------------------------------


def test_diffuser_static_case():
    outlet = diffuser(288.15, 101.325, 0.0, 0.9, COLD_AIR)
    assert outlet.T2 == 288.15
    assert outlet.P2 == 101.325


def test_diffuser_value_uses_kilojoule_conversion():
    outlet = diffuser(250.0, 50.0, 250.0, 0.9, COLD_AIR)
    T2 = 250.0 + 250.0**2 / (2.0 * 1.005 * 1000.0)
    T2s = 250.0 + 0.9 * (T2 - 250.0)
    assert outlet.T2 == pytest.approx(T2)
    assert outlet.T2s == pytest.approx(T2s)
    assert outlet.P2 == pytest.approx(50.0 * (T2s / 250.0) ** 3.5)


def test_diffuser_efficiency_only_affects_pressure():
    poor = diffuser(250.0, 50.0, 250.0, 0.7, COLD_AIR)
    good = diffuser(250.0, 50.0, 250.0, 1.0, COLD_AIR)
    assert poor.T2 == good.T2
    assert poor.P2 < good.P2


# --- Compressor ---------------------------------------------------------------


def test_compressor_values():
    outlet = compressor(300.0, 100.0, 10.0, 0.85, COLD_AIR)
    T3s = 300.0 * 10.0 ** (0.4 / 1.4)
    T3 = 300.0 + (T3s - 300.0) / 0.85
    assert outlet.P3 == pytest.approx(1000.0)
    assert outlet.T3s == pytest.approx(T3s)
    assert outlet.T3 == pytest.approx(T3)
    assert outlet.w_c == pytest.approx(1.005 * (T3 - 300.0))


def test_ideal_compressor_reaches_isentropic_temperature():
    outlet = compressor(300.0, 100.0, 10.0, 1.0, COLD_AIR)
    assert outlet.T3 == pytest.approx(outlet.T3s)


# --- Combustor ----------------------------------------------------------------


def test_combustor_with_fuel_mass():
    outlet = combustor(650.0, 1000.0, 1400.0, 0.99, 0.04, LHV, COLD_AIR, HOT_GAS, True)
    f = (1.148 * 1400.0 - 1.005 * 650.0) / (0.99 * LHV - 1.148 * 1400.0)
    assert outlet.P4 == pytest.approx(960.0)
    assert outlet.f == pytest.approx(f)
    assert outlet.mass_ratio == pytest.approx(1.0 + f)
    assert outlet.q_in == pytest.approx(1.148 * 1400.0 * (1.0 + f) - 1.005 * 650.0)
    assert outlet.q_in == pytest.approx(f * 0.99 * LHV)


def test_combustor_without_fuel_mass_cold_air_reduces_to_spec_form():
    outlet = combustor(650.0, 1000.0, 1400.0, 0.95, 0.0, LHV, COLD_AIR, COLD_AIR, False)
    assert outlet.f == pytest.approx(1.005 * (1400.0 - 650.0) / (0.95 * LHV))
    assert outlet.mass_ratio == 1.0
    assert outlet.q_in == pytest.approx(1.005 * (1400.0 - 650.0))


def test_combustor_without_fuel_mass_two_gas_closes_energy_balance():
    outlet = combustor(650.0, 1000.0, 1400.0, 0.95, 0.0, LHV, COLD_AIR, HOT_GAS, False)
    assert outlet.mass_ratio == 1.0
    assert outlet.q_in == pytest.approx(1.148 * 1400.0 - 1.005 * 650.0)
    assert outlet.q_in == pytest.approx(outlet.f * 0.95 * LHV)


# --- Turbine ------------------------------------------------------------------


def test_turbine_values():
    outlet = turbine(1400.0, 1000.0, 350.0, 1.02, 0.88, 0.98, HOT_GAS)
    T5 = 1400.0 - 350.0 / (1.02 * 1.148 * 0.98)
    T5s = 1400.0 - (1400.0 - T5) / 0.88
    assert outlet.T5 == pytest.approx(T5)
    assert outlet.T5s == pytest.approx(T5s)
    assert outlet.P5 == pytest.approx(1000.0 * (T5s / 1400.0) ** (1.333 / 0.333))
    assert outlet.w_t == pytest.approx(350.0 / 0.98)


def test_turbine_with_impossible_expansion_gives_zero_pressure():
    outlet = turbine(800.0, 1000.0, 900.0, 1.0, 0.6, 1.0, COLD_AIR)
    assert outlet.T5s <= 0.0
    assert outlet.P5 == 0.0


# --- Nozzle -------------------------------------------------------------------


def test_nozzle_values():
    outlet = nozzle(1000.0, 300.0, 100.0, 0.95, HOT_GAS)
    T6s = 1000.0 * (100.0 / 300.0) ** (0.333 / 1.333)
    T6 = 1000.0 - 0.95 * (1000.0 - T6s)
    assert outlet.expands
    assert outlet.T6s == pytest.approx(T6s)
    assert outlet.T6 == pytest.approx(T6)
    assert outlet.P6 == 100.0
    assert outlet.V6 == pytest.approx(math.sqrt(2.0 * 1.148 * 1000.0 * (1000.0 - T6)))


@pytest.mark.parametrize("P5", [100.0, 80.0, 0.0])
def test_nozzle_without_pressure_ratio_produces_no_jet(P5):
    outlet = nozzle(900.0, P5, 100.0, 0.95, COLD_AIR)
    assert not outlet.expands
    assert outlet.V6 == 0.0
    assert outlet.T6 == 900.0
    assert outlet.P6 == 100.0


# --- Warning table (SPEC 7) ---------------------------------------------------


def limits_warnings(**changes):
    """Evaluate the warning table for a healthy state with the given values changed."""
    state = {
        "T3": 650.0,
        "T4": 1400.0,
        "P0": 101.325,
        "P5": 300.0,
        "f": 0.02,
        "thrust": 40000.0,
        "s_gen": {"diffuser": 0.0, "compressor": 0.05, "turbine": 0.04, "nozzle": 0.02},
        "T_blade_limit": 1650.0,
    }
    state.update(changes)
    return check_operating_limits(**state)


def test_healthy_state_has_no_warnings():
    assert limits_warnings() == []


@pytest.mark.parametrize(
    "changes, code, severity, station, invalid",
    [
        ({"T4": 1650.5}, "turbine_overtemperature", "critical", "4", False),
        ({"T4": 1625.0}, "turbine_near_limit", "caution", "4", False),
        ({"T4": 1600.0}, "turbine_near_limit", "caution", "4", False),
        ({"T3": 905.0}, "compressor_discharge_hot", "caution", "3", False),
        ({"f": 0.07}, "fuel_air_above_stoichiometric", "critical", "4", True),
        ({"P5": 101.325}, "no_nozzle_pressure_ratio", "critical", "5", True),
        ({"T4": 640.0}, "combustor_removes_heat", "critical", "4", True),
        ({"thrust": -5.0}, "negative_thrust", "caution", "6", False),
    ],
)
def test_warning_table(changes, code, severity, station, invalid):
    matches = [warning for warning in limits_warnings(**changes) if warning.code == code]
    assert len(matches) == 1
    assert matches[0].severity == severity
    assert matches[0].station == station
    assert matches[0].physically_invalid is invalid
    assert matches[0].message


def test_t4_just_below_caution_band_is_silent():
    assert limits_warnings(T4=1599.9) == []


def test_overtemperature_replaces_near_limit_caution():
    codes = [warning.code for warning in limits_warnings(T4=1700.0)]
    assert "turbine_overtemperature" in codes
    assert "turbine_near_limit" not in codes


def test_adjustable_blade_limit():
    codes = [warning.code for warning in limits_warnings(T4=1500.0, T_blade_limit=1450.0)]
    assert codes == ["turbine_overtemperature"]


def test_second_law_warning_names_the_device_station():
    s_gen = {"diffuser": 0.0, "compressor": 0.05, "turbine": -1e-6, "nozzle": 0.02}
    matches = [warning for warning in limits_warnings(s_gen=s_gen) if warning.code == "second_law_violation"]
    assert len(matches) == 1
    assert matches[0].station == "5"
    assert matches[0].severity == "critical"


def test_second_law_check_allows_round_off_and_undefined_values():
    s_gen = {"diffuser": -5e-13, "compressor": 0.05, "turbine": 0.04, "nozzle": None}
    assert limits_warnings(s_gen=s_gen) == []
