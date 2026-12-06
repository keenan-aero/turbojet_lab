"""SPEC Section 6 item 7: Borgnakke & Sonntag, 10th ed., Example 10.5 (ideal jet-propulsion cycle).

The book's numbers are entered in TEXTBOOK_CASE in analysis/textbook_case.py. The book
itself stays in reference/ (git-ignored).
"""

import dataclasses

import pytest

from analysis import validation
from analysis.textbook_case import NOT_APPLICABLE, TEXTBOOK_CASE

# The six quantities the example works out: T3, T5, T6 (book T2, T4, T5), P5 (book P4),
# the compressor work and V6 (book V5).
COMPARED = ("T3 (book T2) [K]", "T5 (book T4) [K]", "T6 (book T5) [K]", "P5 (book P4) [kPa]",
            "compressor work w_c [kJ/kg]", "V6 (book V5) [m/s]")


def test_textbook_reference_case():
    result = validation.check_textbook_case(TEXTBOOK_CASE)
    assert result.status == validation.PASS, (result.tables[0].rows, result.notes)


def test_every_worked_quantity_is_compared():
    rows = validation.check_textbook_case(TEXTBOOK_CASE).tables[0].rows
    assert tuple(row[0] for row in rows) == COMPARED
    assert all(row[-1] for row in rows)


def test_case_is_the_ideal_static_example():
    case = TEXTBOOK_CASE
    assert "Example 10.5" in case.source and "10th ed." in case.source
    assert (case.P0, case.T0, case.V0, case.r_p, case.T4) == (100.0, 288.2, 0.0, 10.0, 1373.2)
    inputs = validation.textbook_inputs(case)
    assert (inputs.eta_c, inputs.eta_t, inputs.eta_n, inputs.eta_b, inputs.eta_m) == (1.0,) * 5
    assert (inputs.dp_b_frac, inputs.gas_model, inputs.include_fuel_mass) == (0.0, "cold_air", False)


def test_tolerance_covers_rounding_but_not_a_real_error():
    rows = validation.check_textbook_case(TEXTBOOK_CASE).tables[0].rows
    worst = max(row[3] for row in rows)
    assert worst < 0.002  # the book's rounding and its cp = 1.004 give at most about 0.12 %
    assert TEXTBOOK_CASE.relative_tolerance == pytest.approx(0.005)
    # A book value 1 % off would fail.
    wrong = dataclasses.replace(TEXTBOOK_CASE, expected_V6=TEXTBOOK_CASE.expected_V6 * 1.01)
    assert validation.check_textbook_case(wrong).status == validation.FAIL
    wrong = dataclasses.replace(TEXTBOOK_CASE, expected_w_c=TEXTBOOK_CASE.expected_w_c * 0.99)
    assert validation.check_textbook_case(wrong).status == validation.FAIL


def test_propulsive_efficiency_is_marked_not_applicable():
    assert TEXTBOOK_CASE.propulsive_efficiency_definition == NOT_APPLICABLE
    assert TEXTBOOK_CASE.expected_propulsive_efficiency is None
    notes = validation.check_textbook_case(TEXTBOOK_CASE).notes
    assert any(note.startswith("Propulsive efficiency: not applicable") for note in notes)
