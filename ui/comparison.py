"""Comparison Lab builders (SPEC 8.6): presets, the side-by-side table, overlaid T-s and explanations.

Pure functions with no Streamlit calls. The first case of a comparison is the
baseline; every other case is compared with it in absolute and percent terms. The
one-line explanation names the largest difference among the headline metrics and
gives the physical reason, built from whichever inputs differ between the cases.
"""

import math
from dataclasses import dataclass, fields

import pandas as pd
import plotly.graph_objects as go

from thermo import EngineInputs, run_cycle
from thermo.atmosphere import ambient_conditions
from thermo.constants import ISA_RHO_SEA_LEVEL, R_AIR
from thermo.engine import COMPONENT_NAMES, STATION_IDS
from ui import theme
from ui.operating import inputs_from_dict, operating_inputs

N_PER_KN = 1000.0  # N/kN
MAX_CASES = 4  # one categorical color per case, all adjacent pairs distinguishable
CASE_COLORS = ("#3987e5", "#d95926", "#199e70", "#c98500")  # dark categorical slots 1-4, fixed order
TS_HEIGHT = 480  # px
PERCENT_FLOOR = 1e-9  # baseline magnitudes below this have no percent difference


@dataclass(frozen=True)
class Case:
    """One operating point to compare: a label, the design inputs and the throttle [%]."""

    label: str
    inputs: EngineInputs
    throttle: int = 100


PRESETS = {
    "Sea level static vs 11 km cruise": (
        Case("Sea level, static", EngineInputs(scale_mass_flow_with_density=True)),
        Case("11 km, 250 m/s", EngineInputs(altitude=11000.0, V0=250.0, scale_mass_flow_with_density=True)),
    ),
    "Cold-air standard vs two-gas model": (
        Case("Cold-air standard", EngineInputs()),
        Case("Two-gas model", EngineInputs(gas_model="two_gas")),
    ),
    "Compressor efficiency 0.85 vs 0.70": (
        Case("eta_c = 0.85", EngineInputs()),
        Case("eta_c = 0.70", EngineInputs(eta_c=0.70)),
    ),
}


def case_from_saved(saved):
    """Turn a saved Free Play case (session-state dict) into a Case."""
    return Case(saved["label"], inputs_from_dict(saved["inputs"]), int(saved["throttle"]))


def steady_result(case):
    """Return the steady CycleResult of a case."""
    return run_cycle(operating_inputs(case.inputs, case.throttle))


# (label, unit, function(result) -> value, display format, headline metric for the explanation)
METRICS = (
    *((f"T{key}", "K", (lambda key: lambda r: r.stations[key].T)(key), ".1f", key in ("3", "5")) for key in STATION_IDS),
    *((f"P{key}", "kPa", (lambda key: lambda r: r.stations[key].P)(key), ".2f", key == "5") for key in STATION_IDS),
    ("Air mass flow", "kg/s", lambda r: r.m_dot_a, ".3f", True),
    ("Fuel mass flow", "kg/s", lambda r: r.m_dot_f, ".4f", True),
    ("Exit mass flow", "kg/s", lambda r: r.m_dot_out, ".3f", False),
    ("Compressor work w_c", "kJ/kg", lambda r: r.w_c, ".1f", True),
    ("Turbine work w_t", "kJ/kg", lambda r: r.w_t, ".1f", False),
    ("Heat added q_in", "kJ/kg", lambda r: r.q_in, ".1f", True),
    ("Heat input rate", "kW", lambda r: r.performance.heat_input_rate, ",.0f", False),
    ("Jet velocity V6", "m/s", lambda r: r.stations["6"].V, ".1f", True),
    ("Thrust", "kN", lambda r: r.performance.thrust / N_PER_KN, ".3f", True),
    ("Specific thrust", "N*s/kg", lambda r: r.performance.specific_thrust, ".1f", True),
    ("TSFC", "g/(kN*s)", lambda r: r.performance.tsfc_g_per_kN_s, ".3f", True),
    ("Thermal efficiency", "-", lambda r: r.performance.eta_th, ".4f", True),
    ("Propulsive efficiency", "-", lambda r: r.performance.eta_p, ".4f", True),
    ("Overall efficiency", "-", lambda r: r.performance.eta_o, ".4f", True),
)

MECHANISMS = {
    "altitude": lambda base, case: (
        f"at {case.inputs.altitude:.0f} m the air is colder ({ambient_conditions(case.inputs.altitude)[0]:.0f} K) and "
        f"thinner ({100 * _density_ratio(case.inputs):.0f} % of sea-level density)"
        + (", so less air passes through the same engine" if case.inputs.scale_mass_flow_with_density else "")
    ),
    "V0": lambda base, case: (
        f"flying at {case.inputs.V0:.0f} m/s adds ram drag m_dot_a*V0 against the jet momentum, while ram compression "
        "raises the overall pressure ratio"
    ),
    "delta_T_amb": lambda base, case: (
        "hotter inlet air raises the compressor work and leaves less room for heat addition below the same T4"
    ),
    "r_p": lambda base, case: (
        "the pressure ratio sets how far the gas can expand (thermal efficiency) and how much compressor work the "
        "turbine must return"
    ),
    "T4": lambda base, case: "the turbine inlet temperature sets the heat added per kilogram and the energy left for the jet",
    "eta_c": lambda base, case: (
        "a less efficient compressor needs more work for the same pressure ratio, so the turbine extracts more and less "
        "pressure is left for the nozzle"
        if case.inputs.eta_c < base.inputs.eta_c
        else "a more efficient compressor needs less work for the same pressure ratio"
    ),
    "eta_t": lambda base, case: "turbine efficiency sets the pressure drop needed to produce the compressor work",
    "eta_n": lambda base, case: "nozzle efficiency sets how much of the enthalpy drop becomes jet kinetic energy",
    "eta_d": lambda base, case: "diffuser efficiency sets the ram pressure recovery",
    "eta_b": lambda base, case: "combustion efficiency sets the fuel needed to reach the same T4",
    "eta_m": lambda base, case: "shaft losses make the turbine supply extra work",
    "dp_b_frac": lambda base, case: "the combustor pressure loss lowers the pressure available for expansion",
    "gas_model": lambda base, case: (
        "the combustion products' higher cp (1.148 vs 1.005 kJ/(kg K)) takes more fuel to heat to the same T4 but gives "
        "more enthalpy per kelvin to the turbine and nozzle"
    ),
    "m_dot_a": lambda base, case: "thrust and fuel flow scale with the air mass flow",
    "LHV": lambda base, case: "the fuel's heating value sets how much fuel each unit of heat needs",
    "include_fuel_mass": lambda base, case: "the fuel's own mass adds to the jet mass flow",
    "scale_mass_flow_with_density": lambda base, case: "the air flow follows ambient density in one case",
    "T_blade_limit": lambda base, case: "only the blade limit differs, which changes warnings, not performance",
    "throttle": lambda base, case: "the throttle sets T4 and the air flow through the spool schedule",
}


def _density_ratio(inputs):
    """Return ambient density relative to the ISA sea-level value."""
    T0, P0 = ambient_conditions(inputs.altitude, inputs.delta_T_amb)
    return P0 / (R_AIR * T0) / ISA_RHO_SEA_LEVEL  # rho0/rho_SL with rho = P/(R*T)


def differing_inputs(base, case):
    """Return the names of the inputs (and throttle) that differ between two cases."""
    names = [field.name for field in fields(EngineInputs) if getattr(base.inputs, field.name) != getattr(case.inputs, field.name)]
    if base.throttle != case.throttle:
        names.append("throttle")
    return names


def _value(getter, result):
    """Return a metric value as a float, with None for undefined metrics."""
    value = getter(result)
    return None if value is None or (isinstance(value, float) and math.isnan(value)) else float(value)


def _percent(value, reference):
    """Return the percent difference from a reference, or None if it is undefined."""
    if value is None or reference is None or abs(reference) < PERCENT_FLOOR:
        return None
    return 100.0 * (value / reference - 1.0)


def comparison_table(cases, results):
    """Return the side-by-side table: each case's value, then the difference from the baseline.

    Inputs:
        cases: list of Case (the first is the baseline).
        results: their CycleResults.
    Output:
        DataFrame of display strings indexed by metric (with unit).
    """
    rows = []
    for label, unit, getter, spec, _ in METRICS:
        row = {"Metric": f"{label} [{unit}]"}
        reference = _value(getter, results[0])
        for case, result in zip(cases, results):
            value = _value(getter, result)
            row[case.label] = "n/a" if value is None else format(value, spec)
        for case, result in zip(cases[1:], results[1:]):
            value = _value(getter, result)
            difference = None if value is None or reference is None else value - reference
            change = _percent(value, reference)
            row[f"{case.label}: change"] = "n/a" if difference is None else format(difference, "+" + spec)
            row[f"{case.label}: change %"] = "n/a" if change is None else f"{change:+.1f} %"
        rows.append(row)
    return pd.DataFrame(rows).set_index("Metric")


def biggest_difference(base_result, result):
    """Return (label, unit, base value, value, percent) of the largest headline difference, or None."""
    best = None
    for label, unit, getter, spec, headline in METRICS:
        if not headline:
            continue
        reference, value = _value(getter, base_result), _value(getter, result)
        change = _percent(value, reference)
        if change is not None and (best is None or abs(change) > abs(best[4])):
            best = (label, unit, format(reference, spec), format(value, spec), change)
    return best


def explanation(base, case, base_result, result):
    """Return a one-line physical explanation of the biggest difference between two cases."""
    biggest = biggest_difference(base_result, result)
    names = differing_inputs(base, case)
    if biggest is None:
        return f"{case.label}: no headline metric can be compared with {base.label}."
    label, unit, reference, value, change = biggest
    if not names:
        return f"{case.label} has the same inputs as {base.label}, so every metric matches."
    reasons = "; ".join(MECHANISMS[name](base, case) for name in names if name in MECHANISMS)
    is_station = label[0] in "TP" and label[1:].isdigit()  # keep "P5" as written
    return (
        f"{case.label} vs {base.label}: the biggest difference is {label if is_station else label.lower()}, "
        f"{reference} -> {value} {unit} "
        f"({change:+.1f} %), because {reasons}."
    )


def overlay_ts(cases, results):
    """Return a T-s diagram with every case's cycle drawn in its own color, stations labeled."""
    figure = go.Figure()
    for color, case, result in zip(CASE_COLORS, cases, results):
        s, T = [], []
        for component in COMPONENT_NAMES:
            path = result.paths[component]
            s.extend(path.s)
            T.extend(path.T)
        figure.add_trace(
            go.Scatter(x=s, y=T, mode="lines", name=case.label, line={"color": color, "width": 2},
                       hovertemplate=f"{case.label}<br>s - s0 = %{{x:.4f}} kJ/(kg K)<br>T = %{{y:.1f}} K<extra></extra>")
        )
        stations = [key for key in STATION_IDS if math.isfinite(result.stations[key].T)]
        figure.add_trace(
            go.Scatter(
                x=[result.stations[key].s for key in stations],
                y=[result.stations[key].T for key in stations],
                mode="markers+text",
                text=stations,
                textposition="top left",
                textfont={"color": theme.INK_SECONDARY, "size": 11},
                marker={"size": 9, "color": color, "line": {"color": theme.SURFACE, "width": 2}},
                showlegend=False,
                hovertemplate=f"{case.label}, station %{{text}}<br>T = %{{y:.1f}} K<extra></extra>",
            )
        )
    figure.update_layout(
        theme.plotly_layout(
            height=TS_HEIGHT,
            title={"text": "T-s diagrams overlaid", "font": {"color": theme.INK_PRIMARY, "size": 15}},
            legend={"orientation": "h", "y": -0.18, "font": {"color": theme.INK_SECONDARY}},
            hovermode="closest",
        )
    )
    figure.update_xaxes(title_text="Entropy relative to ambient, s - s0 [kJ/(kg K)]")
    figure.update_yaxes(title_text="Temperature T [K]")
    return figure
