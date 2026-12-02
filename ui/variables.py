"""Variables of the governing equations, with their live values (SPEC 16.3).

Every symbol the Engineer part pages show under an equation is registered here:
its LaTeX, meaning, units, whether it is a user input, a model result or a constant,
and how to read its live value from the cycle result at the current operating point.
EQUATION_SYMBOLS lists the symbols of each equation, by its LaTeX in ui/equations.py.
tests/test_equation_tables.py checks that every value equals the model and that the
values, plugged back into each equation, reproduce its result.

Inputs set through the throttle schedule (T4 and the air flow at a throttle setting)
count as user inputs: the throttle and maximum T4 are the user's settings.
"""

from dataclasses import dataclass

from thermo.gas import gas_properties
from ui import equations

INPUT = "user input"
RESULT = "model result"
CONSTANT = "constant"


@dataclass(frozen=True)
class Variable:
    """One symbol: LaTeX, meaning, units, kind, number format and a getter of its live value."""

    latex: str
    meaning: str
    units: str
    kind: str
    fmt: str
    get: object  # function(context) -> float


def context(result):
    """Everything the getters need: the cycle result, its inputs and the two gas property sets."""
    cold, hot = gas_properties(result.inputs.gas_model)
    return {"r": result, "i": result.inputs, "cold": cold, "hot": hot}


def _st(station, field):
    return lambda c: getattr(c["r"].stations[station], field)


def _ideal(point):
    return lambda c: c["r"].ideal_points[point].T


def _T2s(c):
    T0, T2 = c["r"].stations["0"].T, c["r"].stations["2"].T
    return T0 + c["i"].eta_d * (T2 - T0)  # thermo.components.diffuser: T2s = T0 + eta_d*(T2 - T0)


VARIABLES = {
    "T0": Variable("T_0", "ambient (free-stream) temperature, ISA plus the day offset", "K", RESULT, "{:.2f}", _st("0", "T")),
    "P0": Variable("P_0", "ambient pressure from the ISA at this altitude", "kPa", RESULT, "{:.3f}", _st("0", "P")),
    "V0": Variable("V_0", "flight speed", "m/s", INPUT, "{:.1f}", lambda c: c["i"].V0),
    "T2": Variable("T_2", "compressor inlet (diffuser exit) temperature", "K", RESULT, "{:.2f}", _st("2", "T")),
    "T2s": Variable("T_{2s}", "temperature an ideal diffuser would recover to the same P2", "K", RESULT, "{:.2f}", _T2s),
    "P2": Variable("P_2", "compressor inlet pressure", "kPa", RESULT, "{:.3f}", _st("2", "P")),
    "eta_d": Variable(r"\eta_d", "diffuser isentropic efficiency", "-", INPUT, "{:.3f}", lambda c: c["i"].eta_d),
    "cp_c": Variable("c_{p,c}", "specific heat of the cold-section air", "kJ/(kg K)", CONSTANT, "{:.3f}",
                     lambda c: c["cold"].cp),
    "k_c": Variable("k", "specific-heat ratio of the cold-section air", "-", CONSTANT, "{:.3f}", lambda c: c["cold"].k),
    "r_p": Variable("r_p", "compressor pressure ratio P3/P2", "-", INPUT, "{:.2f}", lambda c: c["i"].r_p),
    "P3": Variable("P_3", "compressor exit (combustor inlet) pressure", "kPa", RESULT, "{:.2f}", _st("3", "P")),
    "T3s": Variable("T_{3s}", "ideal (isentropic) compressor exit temperature", "K", RESULT, "{:.2f}", _ideal("3s")),
    "T3": Variable("T_3", "actual compressor exit temperature", "K", RESULT, "{:.2f}", _st("3", "T")),
    "eta_c": Variable(r"\eta_c", "compressor isentropic efficiency", "-", INPUT, "{:.3f}", lambda c: c["i"].eta_c),
    "w_c": Variable("w_c", "compressor work per kg of air", "kJ/kg", RESULT, "{:.2f}", lambda c: c["r"].w_c),
    "P4": Variable("P_4", "combustor exit (turbine inlet) pressure", "kPa", RESULT, "{:.2f}", _st("4", "P")),
    "dp_b": Variable(r"\Delta P_b/P_3", "combustor total-pressure loss fraction", "-", INPUT, "{:.3f}",
                     lambda c: c["i"].dp_b_frac),
    "m_dot_a": Variable(r"\dot m_a", "air mass flow at this throttle setting", "kg/s", INPUT, "{:.3f}",
                        lambda c: c["r"].m_dot_a),
    "m_dot_f": Variable(r"\dot m_f", "fuel mass flow", "kg/s", RESULT, "{:.4f}", lambda c: c["r"].m_dot_f),
    "eta_b": Variable(r"\eta_b", "combustion efficiency", "-", INPUT, "{:.3f}", lambda c: c["i"].eta_b),
    "LHV": Variable("LHV", "lower heating value of Jet-A", "kJ/kg", INPUT, "{:,.0f}", lambda c: c["i"].LHV),
    "cp_h": Variable("c_{p,h}", "specific heat of the hot-section gas (equals c_p,c for cold air)", "kJ/(kg K)",
                     CONSTANT, "{:.3f}", lambda c: c["hot"].cp),
    "k_h": Variable("k_h", "specific-heat ratio of the hot-section gas", "-", CONSTANT, "{:.3f}", lambda c: c["hot"].k),
    "T4": Variable("T_4", "turbine inlet temperature at this throttle setting", "K", INPUT, "{:.2f}", _st("4", "T")),
    "f": Variable("f", "fuel-air ratio m_dot_f/m_dot_a", "-", RESULT, "{:.5f}", lambda c: c["r"].f),
    "q_in": Variable("q_{in}", "heat added per kg of air", "kJ/kg", RESULT, "{:.2f}", lambda c: c["r"].q_in),
    "T5": Variable("T_5", "turbine exit temperature", "K", RESULT, "{:.2f}", _st("5", "T")),
    "T5s": Variable("T_{5s}", "ideal turbine exit temperature for the same work", "K", RESULT, "{:.2f}", _ideal("5s")),
    "P5": Variable("P_5", "turbine exit (nozzle inlet) pressure", "kPa", RESULT, "{:.2f}", _st("5", "P")),
    "eta_t": Variable(r"\eta_t", "turbine isentropic efficiency", "-", INPUT, "{:.3f}", lambda c: c["i"].eta_t),
    "eta_m": Variable(r"\eta_m", "mechanical (shaft) efficiency", "-", INPUT, "{:.3f}", lambda c: c["i"].eta_m),
    "w_t": Variable("w_t", "turbine work per kg of air", "kJ/kg", RESULT, "{:.2f}", lambda c: c["r"].w_t),
    "T6s": Variable("T_{6s}", "ideal nozzle exit temperature at ambient pressure", "K", RESULT, "{:.2f}", _ideal("6s")),
    "T6": Variable("T_6", "nozzle exit temperature", "K", RESULT, "{:.2f}", _st("6", "T")),
    "P6": Variable("P_6", "nozzle exit pressure (equals P0: full expansion)", "kPa", RESULT, "{:.3f}", _st("6", "P")),
    "eta_n": Variable(r"\eta_n", "nozzle efficiency", "-", INPUT, "{:.3f}", lambda c: c["i"].eta_n),
    "V6": Variable("V_6", "jet (nozzle exit) speed", "m/s", RESULT, "{:.1f}", _st("6", "V")),
    "F": Variable("F", "net thrust", "N", RESULT, "{:,.0f}", lambda c: c["r"].performance.thrust),
    "TSFC": Variable("TSFC", "thrust-specific fuel consumption", "kg/(N s)", RESULT, "{:.3e}",
                     lambda c: c["r"].m_dot_f / c["r"].performance.thrust),
    "Q_in": Variable(r"\dot Q_{in}", "heat release rate", "kW", RESULT, "{:,.0f}",
                     lambda c: c["r"].performance.heat_input_rate),
    "W_t": Variable(r"\dot W_t", "turbine power", "kW", RESULT, "{:,.0f}", lambda c: c["r"].performance.turbine_power),
    "W_c": Variable(r"\dot W_c", "compressor power", "kW", RESULT, "{:,.0f}",
                    lambda c: c["r"].performance.compressor_power),
    "W_loss": Variable(r"\dot W_{loss}", "shaft (bearing and friction) loss", "kW", RESULT, "{:,.1f}",
                       lambda c: c["r"].m_dot_a * c["r"].w_c * (1.0 / c["i"].eta_m - 1.0)),
}

_S = equations.section
_DIFFUSER = _S("Diffuser (stations 0 -> 2)")[2]
_COMPRESSOR = _S("Compressor (stations 2 -> 3)")[2]
_COMBUSTOR = _S("Combustor (stations 3 -> 4)")[2]
_TURBINE = _S("Turbine (stations 4 -> 5)")[2]
_NOZZLE = _S("Nozzle (stations 5 -> 6)")[2]
_SHAFT = equations.SIDE_SECTIONS["shaft"][2]
_FUEL = equations.SIDE_SECTIONS["fuel_line"][2]

# The symbols of each part-page equation, in reading order, keyed by the equation's LaTeX.
EQUATION_SYMBOLS = {
    _DIFFUSER[0][0]: ("T2", "T0", "V0", "cp_c"),
    _DIFFUSER[1][0]: ("T2s", "T0", "eta_d", "T2", "P2", "P0", "k_c"),
    _COMPRESSOR[0][0]: ("P3", "r_p", "P2", "T3s", "T2", "k_c"),
    _COMPRESSOR[1][0]: ("T3", "T2", "T3s", "eta_c", "w_c", "cp_c"),
    _COMBUSTOR[0][0]: ("P4", "P3", "dp_b"),
    _COMBUSTOR[1][0]: ("m_dot_a", "cp_c", "T3", "m_dot_f", "eta_b", "LHV", "cp_h", "T4", "f"),
    _COMBUSTOR[2][0]: ("f", "cp_h", "T4", "cp_c", "T3", "eta_b", "LHV"),
    _COMBUSTOR[3][0]: ("q_in", "f", "cp_h", "T4", "cp_c", "T3", "eta_b", "LHV"),
    _TURBINE[0][0]: ("f", "cp_h", "T4", "T5", "eta_m", "w_c"),
    _TURBINE[1][0]: ("T5s", "T4", "T5", "eta_t", "P5", "P4", "k_h"),
    _TURBINE[2][0]: ("w_t", "f", "cp_h", "T4", "T5"),
    _NOZZLE[0][0]: ("T6s", "T5", "P0", "P5", "k_h", "T6", "eta_n", "P6"),
    _NOZZLE[1][0]: ("V6", "cp_h", "T5", "T6"),
    _NOZZLE[2][0]: ("P5", "P0", "V6"),
    _SHAFT[0][0]: ("w_t", "eta_m", "w_c", "f", "cp_h", "T4", "T5"),
    _SHAFT[1][0]: ("W_t", "m_dot_a", "w_t", "W_c", "w_c"),
    _SHAFT[2][0]: ("W_loss", "m_dot_a", "w_c", "eta_m"),
    _FUEL[0][0]: ("m_dot_f", "f", "m_dot_a"),
    _FUEL[1][0]: ("Q_in", "m_dot_f", "eta_b", "LHV"),
    _FUEL[2][0]: ("TSFC", "m_dot_f", "F"),
}


def value(key, ctx):
    """Return a variable's live value."""
    return VARIABLES[key].get(ctx)


def rows(latex, ctx):
    """Return the table rows of one equation: (symbol LaTeX, meaning, units, value text, kind)."""
    out = []
    for key in EQUATION_SYMBOLS[latex]:
        variable = VARIABLES[key]
        number = variable.get(ctx)
        out.append((variable.latex, variable.meaning, variable.units, variable.fmt.format(number), variable.kind))
    return out


def markdown_table(latex, ctx):
    """Return one equation's variable table as Markdown (symbols typeset with KaTeX)."""
    lines = ["| Symbol | Meaning | Units | Value now | Type |", "|---|---|---|---:|---|"]
    for symbol, meaning, units, number, kind in rows(latex, ctx):
        lines.append(f"| ${symbol}$ | {meaning} | {units} | {number} | {kind} |")
    return "\n".join(lines)


def placeholders(ctx):
    """Every variable's live value, formatted, for {placeholders} in the explanations."""
    return {key: variable.fmt.format(variable.get(ctx)) for key, variable in VARIABLES.items()}
