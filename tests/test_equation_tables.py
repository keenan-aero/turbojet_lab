"""Variable tables under the Engineer part-page equations (SPEC 16.3 and 16.6).

Every live value must equal the model, and the values, plugged back into each
equation, must reproduce its result. The checks run at several operating points,
including flight, a combustor pressure loss, a shaft loss and the two-gas model.
"""

import math
from dataclasses import replace

import pytest

from thermo import EngineInputs, run_cycle
from ui import equations, part_view, parts, plots, variables
from ui.operating import operating_inputs
from ui.state import INPUT_DEFAULTS

DESIGN = EngineInputs(**INPUT_DEFAULTS)
POINTS = {
    "default": (DESIGN, 100.0),
    "two_gas_part_throttle": (replace(DESIGN, gas_model="two_gas"), 60.0),
    "flight_losses": (replace(DESIGN, altitude=8000.0, V0=200.0, dp_b_frac=0.04, eta_m=0.98, eta_d=0.9), 85.0),
    "no_fuel_mass": (replace(DESIGN, include_fuel_mass=False), 100.0),
}
S = equations.section
DIFFUSER = S("Diffuser (stations 0 -> 2)")[2]
COMPRESSOR = S("Compressor (stations 2 -> 3)")[2]
COMBUSTOR = S("Combustor (stations 3 -> 4)")[2]
TURBINE = S("Turbine (stations 4 -> 5)")[2]
NOZZLE = S("Nozzle (stations 5 -> 6)")[2]
SHAFT = equations.SIDE_SECTIONS["shaft"][2]
FUEL = equations.SIDE_SECTIONS["fuel_line"][2]


def checks(v, inputs, result):
    """(LaTeX, [(left side, right side), ...]) for every part-page equation, from the table values v."""
    mass = 1.0 + v["f"] if inputs.include_fuel_mass else 1.0
    return [
        (DIFFUSER[0][0], [(v["T2"], v["T0"] + v["V0"] ** 2 / (2.0 * v["cp_c"] * 1000.0))]),
        (DIFFUSER[1][0], [(v["P2"], v["P0"] * (v["T2s"] / v["T0"]) ** (v["k_c"] / (v["k_c"] - 1.0)))]),
        (COMPRESSOR[0][0], [(v["P3"], v["r_p"] * v["P2"]), (v["T3s"], v["T2"] * v["r_p"] ** ((v["k_c"] - 1.0) / v["k_c"]))]),
        (COMPRESSOR[1][0], [(v["T3"], v["T2"] + (v["T3s"] - v["T2"]) / v["eta_c"]), (v["w_c"], v["cp_c"] * (v["T3"] - v["T2"]))]),
        (COMBUSTOR[0][0], [(v["P4"], v["P3"] * (1.0 - v["dp_b"]))]),
        (COMBUSTOR[1][0], [(v["m_dot_a"] * v["cp_c"] * v["T3"] + v["m_dot_f"] * v["eta_b"] * v["LHV"],
                            (v["m_dot_a"] + v["m_dot_f"]) * v["cp_h"] * v["T4"]),
                           (v["f"], (v["cp_h"] * v["T4"] - v["cp_c"] * v["T3"]) / (v["eta_b"] * v["LHV"] - v["cp_h"] * v["T4"]))]
         if inputs.include_fuel_mass else []),
        (COMBUSTOR[2][0], [] if inputs.include_fuel_mass else
         [(v["f"], (v["cp_h"] * v["T4"] - v["cp_c"] * v["T3"]) / (v["eta_b"] * v["LHV"]))]),
        (COMBUSTOR[3][0], [(v["q_in"], mass * v["cp_h"] * v["T4"] - v["cp_c"] * v["T3"]), (v["q_in"], v["f"] * v["eta_b"] * v["LHV"])]),
        (TURBINE[0][0], [(mass * v["cp_h"] * (v["T4"] - v["T5"]) * v["eta_m"], v["w_c"])]),
        (TURBINE[1][0], [(v["T5s"], v["T4"] - (v["T4"] - v["T5"]) / v["eta_t"]),
                         (v["P5"], v["P4"] * (v["T5s"] / v["T4"]) ** (v["k_h"] / (v["k_h"] - 1.0)))]),
        (TURBINE[2][0], [(v["w_t"], mass * v["cp_h"] * (v["T4"] - v["T5"]))]),
        (NOZZLE[0][0], [(v["T6s"], v["T5"] * (v["P0"] / v["P5"]) ** ((v["k_h"] - 1.0) / v["k_h"])),
                        (v["T6"], v["T5"] - v["eta_n"] * (v["T5"] - v["T6s"])), (v["P6"], v["P0"])]),
        (NOZZLE[1][0], [(v["V6"], math.sqrt(2.0 * v["cp_h"] * 1000.0 * (v["T5"] - v["T6"])))]),
        (NOZZLE[2][0], [(v["P5"] > v["P0"], v["V6"] > 0.0)]),
        (SHAFT[0][0], [(v["w_t"] * v["eta_m"], v["w_c"])]),
        (SHAFT[1][0], [(v["W_t"], v["m_dot_a"] * v["w_t"]), (v["W_c"], v["m_dot_a"] * v["w_c"])]),
        (SHAFT[2][0], [(v["W_loss"], plots.energy_flows(result)["shaft_loss"])]),
        (FUEL[0][0], [(v["m_dot_f"], v["f"] * v["m_dot_a"])]),
        (FUEL[1][0], [(v["Q_in"], v["m_dot_f"] * v["eta_b"] * v["LHV"])]),
        (FUEL[2][0], [(v["TSFC"], result.performance.tsfc_kg_per_N_h / 3600.0)]),
    ]


def point(name):
    design, throttle = POINTS[name]
    result = run_cycle(operating_inputs(design, throttle))
    ctx = variables.context(result)
    return result, ctx, {key: variables.value(key, ctx) for key in variables.VARIABLES}


def part_page_equations():
    for key in parts.PART_KEYS:
        _, _, group = equations.part_section(key, parts.PARTS[key].component)
        for latex, _ in group:
            yield key, latex


def test_every_part_page_equation_has_a_table():
    found = {latex for _, latex in part_page_equations()}
    assert found == set(variables.EQUATION_SYMBOLS)
    for symbols in variables.EQUATION_SYMBOLS.values():
        assert symbols and all(symbol in variables.VARIABLES for symbol in symbols)


def test_every_variable_has_meaning_units_and_a_kind():
    for variable in variables.VARIABLES.values():
        assert variable.latex and variable.meaning and variable.units
        assert variable.kind in (variables.INPUT, variables.RESULT, variables.CONSTANT)


@pytest.mark.parametrize("name", sorted(POINTS))
def test_values_plugged_into_each_equation_reproduce_it(name):
    result, _, v = point(name)
    covered = set()
    for latex, pairs in checks(v, result.inputs, result):
        covered.add(latex)
        for left, right in pairs:
            if isinstance(left, bool):
                assert left == right, latex
            else:
                assert left == pytest.approx(right, rel=1e-9, abs=1e-9), latex
    assert covered == set(variables.EQUATION_SYMBOLS)


@pytest.mark.parametrize("name", sorted(POINTS))
def test_live_values_equal_the_model(name):
    result, ctx, v = point(name)
    st, inputs = result.stations, result.inputs
    for station in ("0", "2", "3", "4", "5", "6"):
        for prefix, field in (("T", "T"), ("P", "P")):
            assert v[f"{prefix}{station}"] == getattr(st[station], field)
    assert v["V6"] == st["6"].V and v["f"] == result.f and v["w_c"] == result.w_c and v["w_t"] == result.w_t
    assert v["m_dot_f"] == result.m_dot_f and v["m_dot_a"] == result.m_dot_a and v["q_in"] == result.q_in
    assert v["T4"] == inputs.T4 and v["r_p"] == inputs.r_p and v["eta_c"] == inputs.eta_c
    assert (v["T3s"], v["T5s"], v["T6s"]) == tuple(result.ideal_points[p].T for p in ("3s", "5s", "6s"))
    assert v["F"] == result.performance.thrust and v["Q_in"] == result.performance.heat_input_rate


def test_tables_render_with_every_symbol_and_value():
    result, ctx, _ = point("default")
    latex = COMPRESSOR[1][0]
    table = variables.markdown_table(latex, ctx)
    assert table.count("\n") == 1 + len(variables.EQUATION_SYMBOLS[latex])
    assert "$T_3$" in table and f"{result.stations['3'].T:.2f}" in table and "model result" in table
    assert "user input" in table and "constant" in table


@pytest.mark.parametrize("key", parts.PART_KEYS)
def test_what_this_means_is_filled_from_the_model(key):
    import re

    values = part_view.page_values(key, DESIGN, 100.0, "engineer")
    text = parts.text(key, "engineer")["meaning"]
    from ui import content

    filled = content.fill(text, values)
    assert not re.search(r"\{\w+\}", filled), key
    assert parts.text(key, "engineer")["key_idea"]
