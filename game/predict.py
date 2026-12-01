"""Predict Then Verify, an Engineer mission (SPEC 15.5). Pure functions.

The app shows a component's inputs and asks for one hand-calculated value: the
compressor exit temperature T3, the compressor work w_c, the turbine exit
temperature T5 or the nozzle exit velocity V6. The answer comes from the model's own
component functions (thermo.components) evaluated at the inputs exactly as
displayed (rounded), so a correct hand calculation cannot miss by rounding. An
answer within 1 % passes; the full worked solution is shown afterwards. The inputs
are random for each attempt.
"""

import math
import random
from dataclasses import dataclass

from thermo.components import compressor, nozzle, turbine
from thermo.constants import GAS_MODEL_COLD_AIR
from thermo.gas import gas_properties, isentropic_temperature_ratio

KINDS = ("T3", "w_c", "T5", "V6")
TOLERANCE = 0.01  # -, relative error accepted (1 %)
PASS_COUNT = 3  # right answers to complete the mission
P_REFERENCE = 101.325  # kPa, compressor inlet pressure (it does not affect T3 or w_c)
J_PER_KJ = 1000.0


@dataclass(frozen=True)
class Question:
    """One question.

    Fields:
        kind: "T3", "w_c", "T5" or "V6".
        givens: ((symbol, value, units), ...) as displayed (already rounded).
        answer: the model's value at those givens.
        units: units of the answer.
        steps: ((LaTeX, explanation), ...) of the worked solution.
    """

    kind: str
    givens: tuple
    answer: float
    units: str
    steps: tuple


def _gas():
    """Return (cold, hot) gas properties of the default (cold-air standard) model."""
    return gas_properties(GAS_MODEL_COLD_AIR)


def _compressor_question(kind, rng):
    cold, _ = _gas()
    T2 = round(rng.uniform(250.0, 310.0), 1)
    r_p = round(rng.uniform(6.0, 30.0), 1)
    eta_c = round(rng.uniform(0.78, 0.92), 2)
    outlet = compressor(T2, P_REFERENCE, r_p, eta_c, cold)
    exponent = (cold.k - 1.0) / cold.k
    givens = (("T_2", T2, "K"), ("r_p", r_p, "-"), ("\\eta_c", eta_c, "-"), ("k", cold.k, "-"),
              ("c_p", cold.cp, "kJ/(kg K)"))
    steps = (
        (f"T_{{3s}} = T_2\\, r_p^{{(k-1)/k}} = {T2:g} \\times {r_p:g}^{{{exponent:.4f}}} = {outlet.T3s:.2f}\\ \\mathrm{{K}}",
         "Ideal (isentropic) exit temperature."),
        (f"T_3 = T_2 + \\frac{{T_{{3s}} - T_2}}{{\\eta_c}} = {T2:g} + \\frac{{{outlet.T3s:.2f} - {T2:g}}}{{{eta_c:g}}}"
         f" = {outlet.T3:.2f}\\ \\mathrm{{K}}", "The real compressor needs more work, so the air leaves hotter."),
        (f"w_c = c_p\\,(T_3 - T_2) = {cold.cp:g} \\times ({outlet.T3:.2f} - {T2:g}) = {outlet.w_c:.2f}\\ \\mathrm{{kJ/kg}}",
         "Compressor work per kg of air."),
    )
    if kind == "T3":
        return Question("T3", givens, outlet.T3, "K", steps[:2])
    return Question("w_c", givens, outlet.w_c, "kJ/kg", steps)


def _turbine_question(rng):
    _, hot = _gas()
    T4 = round(rng.uniform(1100.0, 1600.0), 0)
    w_c = round(rng.uniform(200.0, 450.0), 1)
    f = round(rng.uniform(0.015, 0.030), 4)
    eta_t = round(rng.uniform(0.82, 0.92), 2)
    P4 = round(rng.uniform(600.0, 2000.0), 0)
    outlet = turbine(T4, P4, w_c, 1.0 + f, eta_t, 1.0, hot)
    givens = (("T_4", T4, "K"), ("w_c", w_c, "kJ/kg"), ("f", f, "-"), ("\\eta_m", 1.0, "-"),
              ("c_{p,h}", hot.cp, "kJ/(kg K)"))
    steps = (
        ("(1+f)\\,c_{p,h}\\,(T_4 - T_5)\\,\\eta_m = w_c", "The turbine supplies exactly the compressor work."),
        (f"T_5 = T_4 - \\frac{{w_c}}{{(1+f)\\,c_{{p,h}}\\,\\eta_m}} = {T4:g} - \\frac{{{w_c:g}}}{{{1 + f:.4f} \\times "
         f"{hot.cp:g} \\times 1}} = {outlet.T5:.2f}\\ \\mathrm{{K}}", "The pressure ratio and eta_t are not needed for T5."),
    )
    return Question("T5", givens, outlet.T5, "K", steps)


def _nozzle_question(rng):
    _, hot = _gas()
    T5 = round(rng.uniform(850.0, 1200.0), 0)
    P0 = round(rng.uniform(25.0, 101.3), 1)
    P5 = round(P0 * rng.uniform(1.6, 4.5), 1)
    eta_n = round(rng.uniform(0.92, 0.99), 2)
    outlet = nozzle(T5, P5, P0, eta_n, hot)
    ratio = isentropic_temperature_ratio(P0 / P5, hot)
    givens = (("T_5", T5, "K"), ("P_5", P5, "kPa"), ("P_0", P0, "kPa"), ("\\eta_n", eta_n, "-"), ("k_h", hot.k, "-"),
              ("c_{p,h}", hot.cp, "kJ/(kg K)"))
    steps = (
        (f"T_{{6s}} = T_5\\left(\\frac{{P_0}}{{P_5}}\\right)^{{(k-1)/k}} = {T5:g} \\times {ratio:.5f} = "
         f"{outlet.T6s:.2f}\\ \\mathrm{{K}}", "Full expansion to ambient pressure."),
        (f"T_6 = T_5 - \\eta_n\\,(T_5 - T_{{6s}}) = {outlet.T6:.2f}\\ \\mathrm{{K}}", "The real nozzle leaves the gas warmer."),
        (f"V_6 = \\sqrt{{2\\,c_{{p,h}}\\,(T_5 - T_6) \\times 1000}} = \\sqrt{{2 \\times {hot.cp:g} \\times "
         f"{T5 - outlet.T6:.2f} \\times 1000}} = {outlet.V6:.1f}\\ \\mathrm{{m/s}}", "cp in kJ/(kg K) times 1000 gives J/kg."),
    )
    return Question("V6", givens, outlet.V6, "m/s", steps)


def new_question(kind=None, rng=None):
    """Return a random question (of `kind`, or a random kind)."""
    rng = rng or random.Random()
    kind = kind or rng.choice(KINDS)
    if kind in ("T3", "w_c"):
        return _compressor_question(kind, rng)
    if kind == "T5":
        return _turbine_question(rng)
    if kind == "V6":
        return _nozzle_question(rng)
    raise ValueError(f"Unknown question kind: {kind!r}")


def relative_error(question, value):
    """Return |value - answer| / |answer|."""
    return abs(value - question.answer) / abs(question.answer)


def check(question, value):
    """Return True when a hand-calculated value is within 1 % of the model's answer."""
    return value is not None and math.isfinite(value) and relative_error(question, value) <= TOLERANCE
