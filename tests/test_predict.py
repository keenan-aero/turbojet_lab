"""Predict Then Verify (SPEC 15.5 and 15.7): answers from the model at the displayed inputs, 1 % tolerance."""

import math
import random

import pytest

from game import predict
from thermo.components import compressor, nozzle, turbine
from thermo.constants import GAS_MODEL_COLD_AIR
from thermo.gas import gas_properties

COLD, HOT = gas_properties(GAS_MODEL_COLD_AIR)
SEEDS = range(8)


def given(question, symbol):
    return next(value for name, value, _ in question.givens if name == symbol)


def model_answer(question):
    """Recompute the answer with the thermo component functions at the displayed givens."""
    if question.kind in ("T3", "w_c"):
        outlet = compressor(given(question, "T_2"), 101.325, given(question, "r_p"), given(question, "\\eta_c"), COLD)
        return outlet.T3 if question.kind == "T3" else outlet.w_c
    if question.kind == "T5":
        f = given(question, "f")
        return turbine(given(question, "T_4"), 1000.0, given(question, "w_c"), 1.0 + f, 0.9, 1.0, HOT).T5
    return nozzle(given(question, "T_5"), given(question, "P_5"), given(question, "P_0"), given(question, "\\eta_n"), HOT).V6


@pytest.mark.parametrize("kind", predict.KINDS)
@pytest.mark.parametrize("seed", SEEDS)
def test_the_answer_is_the_model_at_the_displayed_inputs(kind, seed):
    question = predict.new_question(kind, random.Random(seed))
    assert question.kind == kind
    assert question.answer == pytest.approx(model_answer(question), rel=1e-12)
    for _, value, _ in question.givens:
        assert value == float(f"{value:g}")  # shown exactly as stored: no hidden digits


@pytest.mark.parametrize("kind", predict.KINDS)
@pytest.mark.parametrize("seed", SEEDS)
def test_tolerance_is_one_percent(kind, seed):
    question = predict.new_question(kind, random.Random(seed))
    answer = question.answer
    assert predict.check(question, answer)
    assert predict.check(question, answer * 1.009) and predict.check(question, answer * 0.991)
    assert not predict.check(question, answer * 1.011) and not predict.check(question, answer * 0.989)
    assert not predict.check(question, None) and not predict.check(question, math.nan)


@pytest.mark.parametrize("kind", predict.KINDS)
def test_the_worked_solution_ends_at_the_answer(kind):
    question = predict.new_question(kind, random.Random(11))
    last = question.steps[-1][0]
    digits = 1 if kind == "V6" else 2
    assert f"{question.answer:.{digits}f}" in last
    assert all(latex and explanation for latex, explanation in question.steps)


def test_inputs_change_between_attempts():
    first = predict.new_question("T3", random.Random(1))
    second = predict.new_question("T3", random.Random(2))
    assert first.givens != second.givens
    assert {predict.new_question(None, random.Random(seed)).kind for seed in range(40)} == set(predict.KINDS)


def test_unknown_kind_is_refused():
    with pytest.raises(ValueError):
        predict.new_question("T9", random.Random(0))
