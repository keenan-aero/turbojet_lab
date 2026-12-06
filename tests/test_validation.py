"""Tests for analysis/validation.py: the SPEC Section 6 checks and the report."""

import builtins
import io
import math
from dataclasses import replace
from pathlib import Path

import pytest

from analysis import validation
from analysis.textbook_case import (
    EFFICIENCY_OVER_HEAT_INPUT,
    EFFICIENCY_OVER_KE_GAIN,
    TEXTBOOK_CASE,
    TextbookCase,
)
from thermo import run_cycle
from thermo.atmosphere import ambient_conditions


@pytest.fixture(scope="module")
def results():
    return validation.run_all_checks()


@pytest.fixture(scope="module")
def full_samples():
    return validation.random_samples()


@pytest.fixture(scope="module")
def unit_samples():
    return {
        gas: validation.random_valid_cases(validation.RANDOM_CASES_PER_MODEL, 11, gas_model=gas, eta_m=1.0)
        for gas in validation.GAS_MODELS
    }


@pytest.fixture(scope="module")
def small_samples():
    return validation.random_samples(cases_per_model=20, seed=5)


def guard_against_file_writes(monkeypatch):
    """Make any attempt to write a file raise, to prove a call is side-effect free."""
    real_open = builtins.open

    def read_only_open(file, mode="r", *args, **kwargs):
        if set(str(mode)) & set("wax+"):
            raise AssertionError(f"attempted to write {file}")
        return real_open(file, mode, *args, **kwargs)

    def refuse(self, *args, **kwargs):
        raise AssertionError(f"attempted to write {self}")

    monkeypatch.setattr(builtins, "open", read_only_open)
    monkeypatch.setattr(io, "open", read_only_open)
    for method in ("write_text", "write_bytes", "mkdir", "touch"):
        monkeypatch.setattr(Path, method, refuse)


# --- The checks on the real model ------------------------------------------------------


def test_all_nine_items_are_reported_in_order(results):
    assert [result.item for result in results] == list(range(1, 10))


def test_every_check_passes_except_the_pending_textbook_case(results):
    for result in results:
        if result.item == 7 and TEXTBOOK_CASE is None:
            assert result.status == validation.SKIPPED
            assert "TODO" in result.summary
        else:
            assert result.status == validation.PASS, f"item {result.item}: {result.summary}"


def test_random_samples_meet_the_spec_minimum(results):
    mass_table = results[0].tables[0]
    assert all(row[2] >= validation.MINIMUM_RANDOM_CASES for row in mass_table.rows)
    assert len(mass_table.rows) == len(validation.MODEL_COMBINATIONS)


def test_energy_residuals_are_at_machine_precision(results):
    for row in results[1].tables[0].rows:
        assert row[3] < 1e-12


def test_optimum_table_covers_every_temperature(results):
    rows = results[5].tables[0].rows
    assert [row[0] for row in rows] == list(validation.OPTIMUM_T4)
    for T4, T2, analytical, numerical, error, _ in rows:
        assert analytical == pytest.approx((T4 / T2) ** 1.75)  # k/(2(k-1)) = 1.4/0.8 for cold air
        assert error < 1e-4


def test_checks_do_not_write_files(monkeypatch):
    """The app's Validation page runs these checks live, so they must not write (SPEC 13)."""
    guard_against_file_writes(monkeypatch)
    checks = validation.run_all_checks()
    assert len(checks) == 9
    assert validation.format_report(checks).startswith("# Validation report")


# --- The checks catch broken results -------------------------------------------------------


def tamper(result, station, **changes):
    """Return a copy of a CycleResult with one station's fields changed."""
    stations = dict(result.stations)
    stations[station] = replace(stations[station], **changes)
    return replace(result, stations=stations)


def with_first_case(samples, key, transform):
    """Return samples with the first case of one model replaced by transform(inputs, result)."""
    inputs, result = samples[key][0]
    return {**samples, key: [(inputs, transform(inputs, result))] + samples[key][1:]}


def test_untampered_full_samples_pass(full_samples, unit_samples):
    """Control for the tampering tests below: the same samples pass when left alone."""
    assert validation.check_mass_conservation(full_samples).status == validation.PASS
    assert validation.check_energy_balance(full_samples, unit_samples).status == validation.PASS
    assert validation.check_component_balances(full_samples).status == validation.PASS


def test_mass_check_fails_when_mass_is_created(full_samples):
    broken = with_first_case(
        full_samples, ("cold_air", True), lambda _, r: tamper(r, "6", m_dot=r.stations["6"].m_dot * 1.001)
    )
    assert validation.check_mass_conservation(broken).status == validation.FAIL


def test_mass_check_fails_with_too_few_cases(small_samples):
    assert validation.check_mass_conservation(small_samples).status == validation.FAIL


def test_energy_check_fails_when_the_jet_is_too_hot(full_samples, unit_samples):
    broken = with_first_case(full_samples, ("two_gas", True), lambda _, r: tamper(r, "6", T=r.stations["6"].T + 1e-3))
    assert validation.check_energy_balance(broken, unit_samples).status == validation.FAIL


def test_component_check_fails_on_a_compressor_error(full_samples):
    key = ("cold_air", False)
    broken = with_first_case(full_samples, key, lambda _, r: tamper(r, "3", T=r.stations["3"].T + 1e-6))
    inputs, result = broken[key][0]
    assert abs(validation.component_residuals(inputs, result)["compressor"]) > validation.COMPONENT_ENERGY_TOLERANCE
    assert validation.check_component_balances(broken).status == validation.FAIL


def test_entropy_generation_is_negative_for_an_impossible_compressor(small_samples):
    inputs, result = small_samples[("cold_air", True)][0]
    ideal_T3 = result.ideal_points["3s"].T
    broken = tamper(result, "3", T=ideal_T3 - 1.0)  # colder than isentropic at the same pressure
    assert validation.entropy_generation(inputs, broken, "compressor") < 0.0


def test_entropy_recomputation_matches_the_model(small_samples):
    for inputs, result in small_samples[("two_gas", True)]:
        for device, *_ in validation.ADIABATIC_DEVICES:
            assert validation.entropy_generation(inputs, result, device) == pytest.approx(
                result.components[device].s_gen, abs=1e-12
            )


# --- Textbook-case machinery (synthetic numbers, not textbook numbers) -------------------


def synthetic_case(**changes):
    """Build a TextbookCase from the model's own ideal-cycle output.

    This exercises the comparison plumbing only. It is not the SPEC 6.7 textbook check,
    which needs the real numbers from the book.
    """
    values = {"source": "synthetic self-consistency case", "P0": 30.0, "T0": 240.0, "V0": 250.0, "r_p": 10.0, "T4": 1300.0, "m_dot_a": 40.0}
    probe = TextbookCase(**values)
    result = run_cycle(validation.textbook_inputs(probe))
    expected = {
        "expected_T": {station: result.stations[station].T for station in ("2", "3", "4", "5", "6")},
        "expected_V6": result.stations["6"].V,
        "expected_propulsive_power": result.performance.thrust * probe.V0 / 1000.0,
        "expected_propulsive_efficiency": result.performance.eta_o,
        "propulsive_efficiency_definition": EFFICIENCY_OVER_HEAT_INPUT,
    }
    expected.update(changes)
    return TextbookCase(**values, **expected)


def test_textbook_inputs_reproduce_the_given_ambient_state():
    case = synthetic_case()
    inputs = validation.textbook_inputs(case)
    T0, P0 = ambient_conditions(inputs.altitude, inputs.delta_T_amb)
    assert P0 == pytest.approx(case.P0, rel=1e-12)
    assert T0 == pytest.approx(case.T0, rel=1e-12)
    assert (inputs.eta_c, inputs.eta_t, inputs.eta_n, inputs.include_fuel_mass) == (1.0, 1.0, 1.0, False)


def test_textbook_check_passes_on_matching_numbers():
    result = validation.check_textbook_case(synthetic_case())
    assert result.status == validation.PASS
    assert len(result.tables[0].rows) == 8


def test_textbook_check_fails_on_a_wrong_temperature():
    case = synthetic_case()
    wrong = dict(case.expected_T, **{"3": case.expected_T["3"] * 1.05})
    assert validation.check_textbook_case(synthetic_case(expected_T=wrong)).status == validation.FAIL


def test_kinetic_energy_definition_compares_with_eta_p():
    probe = run_cycle(validation.textbook_inputs(synthetic_case()))
    case = synthetic_case(
        expected_propulsive_efficiency=probe.performance.eta_p,
        propulsive_efficiency_definition=EFFICIENCY_OVER_KE_GAIN,
    )
    result = validation.check_textbook_case(case)
    assert result.status == validation.PASS
    assert any("eta_p" in row[0] for row in result.tables[0].rows)
    # The same number under the heat-input definition is compared with eta_o, and fails.
    wrong = synthetic_case(expected_propulsive_efficiency=probe.performance.eta_p)
    assert validation.check_textbook_case(wrong).status == validation.FAIL


def test_unset_efficiency_definition_fails_with_instructions():
    result = validation.check_textbook_case(synthetic_case(propulsive_efficiency_definition=None))
    assert result.status == validation.FAIL
    assert any("propulsive_efficiency_definition" in note for note in result.notes)


def test_pressure_and_compressor_work_are_compared():
    probe = run_cycle(validation.textbook_inputs(synthetic_case()))
    case = synthetic_case(expected_P={"5": probe.stations["5"].P}, expected_w_c=probe.w_c, book_states={"5": "4"})
    result = validation.check_textbook_case(case)
    assert result.status == validation.PASS
    labels = [row[0] for row in result.tables[0].rows]
    assert "P5 (book P4) [kPa]" in labels and "compressor work w_c [kJ/kg]" in labels
    assert validation.check_textbook_case(synthetic_case(expected_P={"5": probe.stations["5"].P * 1.05})).status == validation.FAIL
    assert validation.check_textbook_case(synthetic_case(expected_w_c=probe.w_c * 1.05)).status == validation.FAIL


def test_textbook_check_is_skipped_without_numbers():
    result = validation.check_textbook_case(None)
    assert result.status == validation.SKIPPED
    assert "analysis/textbook_case.py" in result.summary


# --- Report and command line --------------------------------------------------------------


def test_report_has_a_summary_and_a_section_per_item(results, tmp_path):
    path = validation.write_report(results, tmp_path / "nested" / "report.md")
    text = path.read_text(encoding="utf-8")
    assert "## Summary" in text
    for result in results:
        assert f"## {result.item}. {result.title}" in text
        assert f"| {result.item} | {result.title} |" in text
    assert "SKIPPED (TODO)" in text or TEXTBOOK_CASE is not None
    assert "| cold-air | included | 250 |" in text


def test_cell_formatting():
    assert validation.format_cell(None, ".2e") == "n/a"
    assert validation.format_cell(math.nan, ".2e") == "n/a"
    assert validation.format_cell(True, "") == "yes"
    assert validation.format_cell(1.23456e-13, ".2e") == "1.23e-13"
    assert validation.format_cell("text", ".2e") == "text"


def test_command_line_writes_the_report(tmp_path, capsys):
    output = tmp_path / "validation_report.md"
    assert validation.main(["--output", str(output)]) == 0
    assert output.is_file()
    assert "Wrote" in capsys.readouterr().out


def test_command_line_rejects_too_few_cases():
    with pytest.raises(SystemExit):
        validation.main(["--cases", "50"])
