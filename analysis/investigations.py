"""Parameter investigations (SPEC Section 9).

Regenerate the committed figures and data offline with:

    python -m analysis.investigations        # writes into results/

Each investigation produces a 300-dpi PNG figure with labeled axes, units and a
legend; the plotted data as CSV; and a paragraph for results/investigations_summary.md
describing the trend and its physical reason. The numbers quoted in each paragraph
are computed from the same data, and tests/test_investigations.py checks every
trend the paragraphs state.

The investigation functions are pure: they return an Investigation holding pandas
DataFrames and a matplotlib Figure built without pyplot (so it is safe in
Streamlit's threads). Only save_investigation(), write_summary() and main() write
files; the app never needs them.

Figure style follows a validated reference data-viz palette. A family of curves for
an ordered parameter (T4, r_p, flight speed, tau) uses one blue ramp from light to
dark; an unordered family (which component, which efficiency) uses the first three
categorical colors, every pair of which stays distinct under color-vision
deficiency. Text stays in neutral ink, and every figure has a legend.
"""

import argparse
import math
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from scipy.optimize import brentq, minimize_scalar

from analysis.validation import ideal_cycle_inputs, optimal_pressure_ratio
from thermo import EngineInputs, run_cycle
from thermo.atmosphere import isa_temperature
from thermo.constants import (
    G_PER_KG,
    J_PER_KJ,
    K_AIR,
    LHV_JET_A,
    SCRIPTED_DURATION,
    SCRIPTED_THROTTLE_SCHEDULE,
    T_BLADE_LIMIT_DEFAULT,
)
from thermo.dynamics import simulate_rk45

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIRECTORY = REPO_ROOT / "results"
SUMMARY_FILENAME = "investigations_summary.md"
FIGURE_DPI = 300
N_PER_KN = 1000.0  # N/kN

# --- Sweep settings ---------------------------------------------------------------
PRESSURE_RATIOS = np.linspace(2.0, 40.0, 153)  # -, step 0.25
CARPET_T4 = (1200.0, 1400.0, 1600.0, 1800.0)  # K
T4_SWEEP = np.arange(800.0, 2000.0 + 1.0, 10.0)  # K
T4_SWEEP_PRESSURE_RATIOS = (5.0, 10.0, 20.0, 30.0)  # -
NO_THRUST_T4_BRACKET = (300.0, 2000.0)  # K, brackets the T4 where P5 = P0
EFFICIENCY_SWEEP = np.linspace(0.7, 1.0, 61)  # -
SWEPT_COMPONENTS = (("eta_c", "compressor"), ("eta_t", "turbine"), ("eta_n", "nozzle"))
SENSITIVITY_STEP = 0.01  # -, efficiency step for the local sensitivity
STATIC_POINT = ("static, sea level", {})
CRUISE_POINT = ("cruise, 11 km, 250 m/s", {"altitude": 11000.0, "V0": 250.0})
ALTITUDE_SWEEP = np.linspace(0.0, 15000.0, 61)  # m
FLIGHT_SPEEDS = (0.0, 100.0, 200.0, 300.0)  # m/s
SPEED_SWEEP = np.linspace(0.0, 300.0, 61)  # m/s
CRUISE_ALTITUDE = 11000.0  # m
EFFICIENCY_QUOTE_SPEED = 50.0  # m/s, lowest flight speed whose efficiencies the summary quotes
TROPOPAUSE = 11000.0  # m
DELTA_T_SWEEP = np.linspace(-30.0, 30.0, 61)  # K
HOT_DAY_PRESSURE_RATIOS = (8.0, 12.0, 20.0)  # -
HOT_DAY_T4 = T_BLADE_LIMIT_DEFAULT  # K, engine held at its blade-temperature limit
HOT_DAY_REFERENCE_PRESSURE_RATIO = 12.0  # -, curve used for the TSFC breakdown in the summary
SPOOL_TAUS = (0.5, 2.0, 5.0)  # s
RISE_FRACTION = 0.95  # -, fraction of the thrust step used for the rise time
TSFC_AXIS_HEADROOM = 1.25  # -, TSFC axis top relative to the largest TSFC at T4 = 2000 K

# --- Style (reference data-viz palette, light surface) ------------------------------
SURFACE = "#fcfcfb"
INK_PRIMARY = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
CRITICAL = "#d03b3b"  # status color: used only for the blade-temperature limit
CATEGORICAL = ("#2a78d6", "#eb6834", "#1baf7a")  # slots 1-3: every pair colorblind-safe
ORDINAL_RAMPS = {  # blue ramp steps 250 -> 700, light to dark for low to high values
    3: ("#86b6ef", "#2a78d6", "#0d366b"),
    4: ("#86b6ef", "#3987e5", "#1c5cab", "#0d366b"),
}
LINE_WIDTH = 1.6  # pt
MARKER_SIZE = 7.0  # pt
LABEL_MIN_GAP = 0.05  # -, smallest spacing of stacked direct labels, as a fraction of the y-axis span
STYLE = {
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.labelsize": 9.5,
    "legend.fontsize": 8.5,
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "text.color": INK_PRIMARY,
    "axes.titlecolor": INK_PRIMARY,
    "axes.labelcolor": INK_SECONDARY,
    "axes.edgecolor": AXIS,
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "grid.linestyle": "-",
    "xtick.color": AXIS,
    "ytick.color": AXIS,
    "xtick.labelcolor": INK_SECONDARY,
    "ytick.labelcolor": INK_SECONDARY,
    "legend.frameon": False,
    "lines.linewidth": LINE_WIDTH,
    "lines.markersize": MARKER_SIZE,
}


@dataclass(frozen=True, eq=False)
class Investigation:
    """One investigation's data, figure and written interpretation.

    Fields:
        number: SPEC Section 9 item number.
        key: file stem for the PNG and CSV files.
        title: heading.
        data: dict of CSV suffix ("" for the main table) -> DataFrame.
        figure: matplotlib Figure.
        settings: one line stating the fixed inputs.
        summary: paragraph describing the trend and its physical reason.
        facts: the computed numbers quoted in the summary, for tests.
    """

    number: int
    key: str
    title: str
    data: dict
    figure: Figure
    settings: str
    summary: str
    facts: dict


# --- Data helpers -------------------------------------------------------------------


def _number(value):
    """Return a float, with None (an undefined metric) as NaN."""
    return math.nan if value is None else float(value)


def cycle_row(result):
    """Flatten the quantities the investigations plot.

    Input:
        result: CycleResult.
    Output:
        Dict with column names that carry units; undefined metrics are NaN.
    Equation: none.
    """
    performance = result.performance
    return {
        "valid": result.valid,
        "thrust_kN": performance.thrust / N_PER_KN,  # [N] to [kN]
        "specific_thrust_N_s_per_kg": performance.specific_thrust,
        "tsfc_g_per_kN_s": _number(performance.tsfc_g_per_kN_s),
        "eta_th": _number(performance.eta_th),
        "eta_p": _number(performance.eta_p),
        "eta_o": _number(performance.eta_o),
        "m_dot_a_kg_s": result.m_dot_a,
        "m_dot_f_kg_s": result.m_dot_f,
        "T3_K": result.stations["3"].T,
        "V6_m_s": result.stations["6"].V,
    }


def sweep(records, make_inputs):
    """Run the cycle at each record and collect the results in a table.

    Inputs:
        records: list of dicts of sweep coordinates (column name -> value).
        make_inputs: function(record) -> EngineInputs.
    Output:
        DataFrame with the coordinates followed by cycle_row() columns.
    Equation: none.
    """
    return pd.DataFrame([{**record, **cycle_row(run_cycle(make_inputs(record)))} for record in records])


def plotted(frame, column):
    """Return a column with physically invalid points set to NaN, so plots leave a gap.

    Inputs:
        frame: DataFrame with a "valid" column.
        column: column name.
    Output:
        numpy array.
    """
    return np.where(frame["valid"].to_numpy(), frame[column].to_numpy(dtype=float), np.nan)


def no_thrust_T4(**overrides):
    """Return the turbine inlet temperature at which P5 = P0 (no nozzle pressure ratio).

    Inputs:
        overrides: EngineInputs fields other than T4.
    Output:
        T4 [K].
    Equation:
        Solves P5(T4) - P0 = 0 with brentq.
    """

    def margin(T4):
        result = run_cycle(EngineInputs(T4=T4, **overrides))
        return result.stations["5"].P - result.stations["0"].P  # P5 - P0 [kPa]

    return brentq(margin, *NO_THRUST_T4_BRACKET, xtol=1e-6)


def _percent(new, old):
    """Return the percent change from old to new."""
    return 100.0 * (new / old - 1.0)


def static_tsfc_identity(V6, eta_th, LHV=LHV_JET_A):
    """Return static-test TSFC from the jet velocity and thermal efficiency.

    Valid only at V0 = 0, where F = m_e*V6 and eta_th = 0.5*m_e*V6^2/(m_dot_f*LHV), so
    TSFC = m_dot_f/F = V6/(2*eta_th*LHV) exactly (tests/test_analytical.py).

    Inputs:
        V6: jet velocity [m/s].
        eta_th: thermal efficiency [-].
        LHV: fuel lower heating value [kJ/kg].
    Output:
        TSFC [g/(kN*s)].
    Equation:
        TSFC = V6/(2*eta_th*LHV*1000) [kg/(N*s)], times 1e6 for [g/(kN*s)].
    """
    return V6 / (2.0 * eta_th * LHV * J_PER_KJ) * G_PER_KG * N_PER_KN  # [kg/(N*s)] to [g/(kN*s)]


def identity_breakdown(start, end):
    """Split a static TSFC change into its jet-velocity and thermal-efficiency parts.

    Inputs:
        start, end: rows (Series) with V6_m_s, eta_th and tsfc_g_per_kN_s at V0 = 0.
    Output:
        Dict of percent changes: "V6", "eta_th" and "tsfc", where
        (1 + tsfc/100) = (1 + V6/100)/(1 + eta_th/100) by the identity.
    Equation:
        TSFC = V6/(2*eta_th*LHV).
    """
    return {
        "V6": _percent(end["V6_m_s"], start["V6_m_s"]),
        "eta_th": _percent(end["eta_th"], start["eta_th"]),
        "tsfc": _percent(end["tsfc_g_per_kN_s"], start["tsfc_g_per_kN_s"]),
    }


def _breakdown_text(changes):
    """Describe an identity breakdown, e.g. "V6 +12.0 % and eta_th +3.0 %, so TSFC +8.7 %"."""
    return f"V6 {changes['V6']:+.1f} % and eta_th {changes['eta_th']:+.1f} %, so TSFC {changes['tsfc']:+.1f} %"


IDENTITY_TEXT = (
    "In a static test TSFC = V6/(2*eta_th*LHV) exactly (thrust is m_e*V6 and the jet kinetic energy is "
    "eta_th times the fuel energy), so TSFC rises whenever the jet speeds up faster than the thermal "
    "efficiency improves."
)


def _span(values, fmt):
    """Format a min-max span of numbers, e.g. "8.2 to 16.4" (one number if both round alike)."""
    low, high = min(values), max(values)
    return format(low, fmt) if format(low, fmt) == format(high, fmt) else f"{format(low, fmt)} to {format(high, fmt)}"


# --- Plot helpers -------------------------------------------------------------------


def new_figure(rows, columns, width, height):
    """Create a styled figure with a grid of axes.

    Inputs:
        rows, columns: subplot grid.
        width, height: figure size [inch].
    Output:
        (Figure, 2-D array of Axes).
    """
    figure = Figure(figsize=(width, height), layout="constrained")
    axes = figure.subplots(rows, columns, squeeze=False)
    return figure, axes


def ramp(count):
    """Return the ordinal blue ramp for count ordered series (3 or 4)."""
    return ORDINAL_RAMPS[count]


def legend_below(figure, handles, columns):
    """Place one shared legend under the panels.

    Inputs:
        figure: Figure.
        handles: list of artists with labels.
        columns: legend columns.
    """
    figure.legend(handles=handles, loc="outside lower center", ncols=columns, handlelength=2.6)


def color_key(color, label, linestyle="-"):
    """Return a legend handle for a colored line."""
    return Line2D([], [], color=color, linestyle=linestyle, linewidth=LINE_WIDTH, label=label)


def style_key(label, linestyle="-", marker=None, filled=True):
    """Return a neutral legend handle that explains a line style or marker."""
    return Line2D(
        [],
        [],
        color=INK_SECONDARY,
        linestyle=linestyle if marker is None else "none",
        linewidth=LINE_WIDTH,
        marker=marker,
        markerfacecolor=INK_SECONDARY if filled else SURFACE,
        markeredgecolor=INK_SECONDARY,
        label=label,
    )


def label_line_ends(axis, curves):
    """Direct-label curves just right of their last plotted points, in neutral ink.

    Labels closer than LABEL_MIN_GAP of the y-axis span are nudged upward so they
    never overlap. Call after everything is plotted, so the y-limits are final.

    Inputs:
        axis: Axes.
        curves: list of (x array, y array, label text).
    """
    ends = []
    for x, y, text in curves:
        finite = np.flatnonzero(np.isfinite(y))
        if finite.size:
            ends.append([float(y[finite[-1]]), float(x[finite[-1]]), text])
    low, high = axis.get_ylim()
    gap = LABEL_MIN_GAP * (high - low)
    ends.sort()
    for lower, upper in zip(ends, ends[1:]):
        upper[0] = max(upper[0], lower[0] + gap)  # stack upward, keeping the curves' order
    for y_label, x_end, text in ends:
        axis.annotate(
            text, (x_end, y_label), xytext=(5, 0), textcoords="offset points", va="center", color=INK_SECONDARY
        )


def blade_limit_line(axis, label=False):
    """Mark the default turbine blade-temperature limit on a T4 axis.

    Inputs:
        axis: Axes with T4 on x.
        label: write the limit's name beside the line.
    """
    axis.axvline(T_BLADE_LIMIT_DEFAULT, color=CRITICAL, linewidth=1.0, linestyle=(0, (4, 3)))
    if label:
        axis.annotate(
            f"blade limit {T_BLADE_LIMIT_DEFAULT:.0f} K",
            (T_BLADE_LIMIT_DEFAULT, 0.02),
            xycoords=("data", "axes fraction"),
            xytext=(-4, 0),
            textcoords="offset points",
            ha="right",
            color=INK_SECONDARY,
        )


# --- 1. Pressure ratio effect -------------------------------------------------------


def pressure_ratio_effect(pressure_ratios=PRESSURE_RATIOS, T4_values=CARPET_T4):
    """SPEC 9.1: specific thrust and TSFC vs r_p for several T4, with the analytical optimum.

    Inputs:
        pressure_ratios: r_p grid [-].
        T4_values: turbine inlet temperatures [K].
    Output:
        Investigation.
    Equations:
        Ideal optimum r_p,opt = (T4/T2)^(k/(2(k-1))); the real engine's optimum is found
        with minimize_scalar.
    """
    records = [
        {"T4_K": T4, "r_p": float(r_p), "cycle": cycle}
        for T4 in T4_values
        for r_p in pressure_ratios
        for cycle in ("real", "ideal")
    ]
    factories = {"real": EngineInputs, "ideal": ideal_cycle_inputs}
    data = sweep(records, lambda record: factories[record["cycle"]](T4=record["T4_K"], r_p=record["r_p"]))

    T2 = isa_temperature(0.0)  # K, static sea level: T2 = T0
    optima = []
    for T4 in T4_values:
        analytical = optimal_pressure_ratio(T4, T2)
        ideal_peak = run_cycle(ideal_cycle_inputs(T4=T4, r_p=analytical)).performance.specific_thrust
        real = minimize_scalar(
            lambda r_p, T4=T4: -run_cycle(EngineInputs(T4=T4, r_p=r_p)).performance.specific_thrust,
            bounds=(pressure_ratios[0], pressure_ratios[-1]),
            method="bounded",
            options={"xatol": 1e-6},
        )
        real_tsfc = data[(data["T4_K"] == T4) & (data["cycle"] == "real")]
        best_tsfc = real_tsfc.loc[real_tsfc["tsfc_g_per_kN_s"].idxmin()]
        optima.append(
            {
                "T4_K": T4,
                "r_p_opt_ideal_analytical": analytical,
                "specific_thrust_ideal_peak_N_s_per_kg": ideal_peak,
                "r_p_opt_real_numerical": float(real.x),
                "specific_thrust_real_peak_N_s_per_kg": -float(real.fun),
                "r_p_min_tsfc_real_on_grid": float(best_tsfc["r_p"]),
                "min_tsfc_real_g_per_kN_s": float(best_tsfc["tsfc_g_per_kN_s"]),
            }
        )
    optima = pd.DataFrame(optima)

    colors = ramp(len(T4_values))
    with matplotlib.rc_context(STYLE):
        figure, axes = new_figure(1, 2, 11.0, 4.6)
        thrust_axis, tsfc_axis = axes[0]
        for color, T4, (_, optimum) in zip(colors, T4_values, optima.iterrows()):
            for cycle, linestyle in (("real", "-"), ("ideal", (0, (5, 3)))):
                curve = data[(data["T4_K"] == T4) & (data["cycle"] == cycle)]
                thrust_axis.plot(curve["r_p"], plotted(curve, "specific_thrust_N_s_per_kg"), color=color, linestyle=linestyle)
            thrust_axis.plot(
                optimum["r_p_opt_ideal_analytical"],
                optimum["specific_thrust_ideal_peak_N_s_per_kg"],
                marker="D",
                markerfacecolor=SURFACE,
                markeredgecolor=color,
                markeredgewidth=1.6,
                linestyle="none",
            )
            thrust_axis.plot(
                optimum["r_p_opt_real_numerical"],
                optimum["specific_thrust_real_peak_N_s_per_kg"],
                marker="o",
                color=color,
                markeredgecolor=SURFACE,
                markeredgewidth=1.5,
                linestyle="none",
            )
            real_curve = data[(data["T4_K"] == T4) & (data["cycle"] == "real")]
            tsfc_axis.plot(real_curve["r_p"], plotted(real_curve, "tsfc_g_per_kN_s"), color=color)
        thrust_axis.set(
            title="(a) Specific thrust",
            xlabel="Compressor pressure ratio r_p [-]",
            ylabel="Specific thrust F/m_dot_a [N*s/kg]",
            xlim=(0, pressure_ratios[-1]),
        )
        tsfc_axis.set(
            title="(b) TSFC, real engine",
            xlabel="Compressor pressure ratio r_p [-]",
            ylabel="TSFC [g/(kN*s)]",
            xlim=(0, pressure_ratios[-1]),
        )
        handles = [color_key(color, f"T4 = {T4:.0f} K") for color, T4 in zip(colors, T4_values)]
        handles += [
            style_key("real engine (default efficiencies)"),
            style_key("ideal cycle", linestyle=(0, (5, 3))),
            style_key("analytical optimum, ideal", marker="D", filled=False),
            style_key("numerical optimum, real", marker="o"),
        ]
        legend_below(figure, handles, 4)

    analytical = optima["r_p_opt_ideal_analytical"].to_numpy()
    real_optimum = optima["r_p_opt_real_numerical"].to_numpy()
    peak_loss = 100.0 * (1.0 - optima["specific_thrust_real_peak_N_s_per_kg"] / optima["specific_thrust_ideal_peak_N_s_per_kg"])
    beyond = optima["r_p_min_tsfc_real_on_grid"] >= pressure_ratios[-1]
    tsfc_phrases = [
        f"near r_p = {row['r_p_min_tsfc_real_on_grid']:.0f} at {row['T4_K']:.0f} K" for _, row in optima[~beyond].iterrows()
    ]
    if beyond.any():
        temperatures = optima.loc[beyond, "T4_K"]
        tsfc_phrases.append(f"beyond r_p = {pressure_ratios[-1]:.0f} at {_span(temperatures, '.0f')} K")
    summary = (
        "Specific thrust rises, peaks and then falls with compressor pressure ratio at every T4 (panel a). In the "
        f"ideal cycle the peak sits exactly at the analytical r_p,opt = (T4/T2)^(k/(2(k-1))), from "
        f"{analytical[0]:.1f} at {T4_values[0]:.0f} K to {analytical[-1]:.1f} at {T4_values[-1]:.0f} K. The real "
        f"engine peaks at lower ratios ({_span(real_optimum, '.1f')}), and its peak specific thrust is "
        f"{_span(peak_loss, '.0f')} % below the ideal peak, because compressor and turbine losses grow with the "
        "pressure ratio. At low r_p there is little expansion "
        "and the thermal efficiency is poor; at high r_p the compressor heats the air so much that little fuel "
        "energy can be added before T4 is reached, so the net work per kilogram falls. A higher T4 raises specific "
        "thrust and moves the optimum to higher r_p. TSFC (panel b) keeps falling well past the thrust optimum "
        f"(its minimum lies {' and '.join(tsfc_phrases)}) because thermal efficiency keeps rising with r_p, so the "
        "ratio that gives the smallest engine for a given thrust is not the one that burns the least fuel."
    )
    return Investigation(
        number=1,
        key="inv1_pressure_ratio",
        title="Pressure ratio effect",
        data={"": data, "optima": optima},
        figure=figure,
        settings=f"Static, sea level, m_dot_a = 50 kg/s; real engine at SPEC 4.2 default efficiencies; ideal cycle with every efficiency 1, cold air, no fuel mass; k = {K_AIR}.",
        summary=summary,
        facts={"analytical": analytical, "real_optimum": real_optimum, "peak_loss_percent": peak_loss.to_numpy()},
    )


# --- 2. Turbine inlet temperature effect ----------------------------------------------


def turbine_inlet_temperature_effect(T4_values=T4_SWEEP, pressure_ratios=T4_SWEEP_PRESSURE_RATIOS):
    """SPEC 9.2: thrust, TSFC and thermal efficiency vs T4 for several r_p.

    Inputs:
        T4_values: T4 grid [K].
        pressure_ratios: r_p values [-].
    Output:
        Investigation.
    Equation: none beyond run_cycle; the no-thrust T4 solves P5 = P0.
    """
    records = [{"r_p": r_p, "T4_K": float(T4)} for r_p in pressure_ratios for T4 in T4_values]
    data = sweep(records, lambda record: EngineInputs(r_p=record["r_p"], T4=record["T4_K"]))
    limits = {r_p: no_thrust_T4(r_p=r_p) for r_p in pressure_ratios}
    tsfc_minimum = {}
    for r_p in pressure_ratios:
        curve = data[data["r_p"] == r_p]
        best = curve.loc[curve["tsfc_g_per_kN_s"].idxmin()]
        tsfc_minimum[r_p] = (float(best["T4_K"]), float(best["tsfc_g_per_kN_s"]))
    hottest = data[data["T4_K"] == T4_values[-1]]
    tsfc_top = TSFC_AXIS_HEADROOM * hottest["tsfc_g_per_kN_s"].max()

    colors = ramp(len(pressure_ratios))
    with matplotlib.rc_context(STYLE):
        figure, axes = new_figure(1, 3, 14.0, 4.6)
        thrust_axis, tsfc_axis, efficiency_axis = axes[0]
        for color, r_p in zip(colors, pressure_ratios):
            curve = data[data["r_p"] == r_p]
            thrust_axis.plot(curve["T4_K"], plotted(curve, "thrust_kN"), color=color)
            tsfc_axis.plot(curve["T4_K"], plotted(curve, "tsfc_g_per_kN_s"), color=color)
            efficiency_axis.plot(curve["T4_K"], plotted(curve, "eta_th"), color=color)
        for axis in (thrust_axis, tsfc_axis, efficiency_axis):
            blade_limit_line(axis, label=axis is thrust_axis)
            axis.set_xlabel("Turbine inlet temperature T4 [K]")
        thrust_axis.set(title="(a) Thrust", ylabel="Thrust [kN]")
        tsfc_axis.set(title="(b) TSFC", ylabel="TSFC [g/(kN*s)]", ylim=(0.9 * data["tsfc_g_per_kN_s"].min(), tsfc_top))
        efficiency_axis.set(title="(c) Thermal efficiency", ylabel="Thermal efficiency eta_th [-]")
        handles = [color_key(color, f"r_p = {r_p:g}") for color, r_p in zip(colors, pressure_ratios)]
        handles.append(color_key(CRITICAL, "turbine blade limit", linestyle=(0, (4, 3))))
        legend_below(figure, handles, len(handles))

    reference = 10.0 if 10.0 in pressure_ratios else pressure_ratios[1]
    reference_curve = data[(data["r_p"] == reference) & data["valid"]]
    lowest, highest = pressure_ratios[0], pressure_ratios[-1]
    below_range = " (below the plotted range)" if limits[lowest] < T4_values[0] else ""
    climb = identity_breakdown(
        reference_curve.loc[reference_curve["tsfc_g_per_kN_s"].idxmin()], reference_curve.iloc[-1]
    )
    summary = (
        f"Thrust rises steadily with T4 at every pressure ratio (panel a; at r_p = {reference:g} from "
        f"{reference_curve['thrust_kN'].iloc[0]:.1f} kN at {reference_curve['T4_K'].iloc[0]:.0f} K to "
        f"{reference_curve['thrust_kN'].iloc[-1]:.1f} kN at {T4_values[-1]:.0f} K): each kilogram of air receives "
        "more heat, the turbine needs a smaller share of the hot-gas enthalpy to drive the compressor, and more is "
        "left for the jet. Thrust exists only above the no-thrust T4 where P5 = P0, which rises from "
        f"{limits[lowest]:.0f} K at r_p = {lowest:g}{below_range} to {limits[highest]:.0f} K at r_p = {highest:g}, "
        "because a higher pressure ratio needs more turbine work. Thermal efficiency (panel c) also rises with T4, since the fixed component losses become "
        "a smaller part of the cycle. TSFC (panel b) instead has a minimum a little above the no-thrust limit "
        f"(at T4 = {tsfc_minimum[reference][0]:.0f} K for r_p = {reference:g}) and then climbs. {IDENTITY_TEXT} "
        f"From that minimum to {T4_values[-1]:.0f} K at r_p = {reference:g}: {_breakdown_text(climb)}. Near the "
        "no-thrust limit the opposite happens: eta_th falls toward zero like V6^2 while V6 falls only linearly, so "
        f"TSFC shoots up. At {T4_values[-1]:.0f} K, raising r_p from {lowest:g} to {highest:g} cuts "
        f"TSFC from {hottest['tsfc_g_per_kN_s'].iloc[0]:.1f} to {hottest['tsfc_g_per_kN_s'].iloc[-1]:.1f} g/(kN*s). "
        f"The blade limit ({T_BLADE_LIMIT_DEFAULT:.0f} K) caps how much thrust T4 can buy."
    )
    return Investigation(
        number=2,
        key="inv2_turbine_inlet_temperature",
        title="Turbine inlet temperature effect",
        data={"": data},
        figure=figure,
        settings=f"Static, sea level, m_dot_a = 50 kg/s, SPEC 4.2 default efficiencies. TSFC axis clipped at {tsfc_top:.0f} g/(kN*s); TSFC grows without bound as thrust goes to 0.",
        summary=summary,
        facts={"no_thrust_T4": limits, "tsfc_minimum": tsfc_minimum, "tsfc_climb": climb},
    )


# --- 3. Component efficiency sensitivity ---------------------------------------------


def _thrust_kN(**inputs):
    """Return net thrust [kN] at the given EngineInputs fields."""
    return run_cycle(EngineInputs(**inputs)).performance.thrust / N_PER_KN


def component_efficiency_sensitivity(efficiencies=EFFICIENCY_SWEEP):
    """SPEC 9.3: thrust vs eta_c, eta_t and eta_n, each varied with the others at default.

    Inputs:
        efficiencies: efficiency grid [-].
    Output:
        Investigation, with a sensitivity table: thrust change over the range and the
        local slope at the default efficiency.
    Equation:
        Local sensitivity dF/d(eta) ~ [F(eta + h) - F(eta - h)]/(2h), h = 0.01.
    """
    points = (STATIC_POINT, CRUISE_POINT)
    records = [
        {"operating_point": label, "component": component, "efficiency": float(eta)}
        for label, _ in points
        for _, component in SWEPT_COMPONENTS
        for eta in efficiencies
    ]
    fields = dict((component, field) for field, component in SWEPT_COMPONENTS)
    settings = dict(points)
    data = sweep(
        records,
        lambda record: EngineInputs(**settings[record["operating_point"]], **{fields[record["component"]]: record["efficiency"]}),
    )

    sensitivity = []
    default = EngineInputs()
    for label, point in points:
        for field, component in SWEPT_COMPONENTS:
            eta0 = getattr(default, field)
            slope = (
                _thrust_kN(**point, **{field: eta0 + SENSITIVITY_STEP}) - _thrust_kN(**point, **{field: eta0 - SENSITIVITY_STEP})
            ) / (2.0 * SENSITIVITY_STEP)  # central difference [kN per unit efficiency]
            curve = data[(data["operating_point"] == label) & (data["component"] == component)]
            sensitivity.append(
                {
                    "operating_point": label,
                    "component": component,
                    "default_efficiency": eta0,
                    "thrust_at_low_kN": float(curve["thrust_kN"].iloc[0]),
                    "thrust_at_1_kN": float(curve["thrust_kN"].iloc[-1]),
                    "thrust_range_kN": float(curve["thrust_kN"].iloc[-1] - curve["thrust_kN"].iloc[0]),
                    "slope_kN_per_point": slope * SENSITIVITY_STEP,  # kN per 0.01 of efficiency
                }
            )
    sensitivity = pd.DataFrame(sensitivity)

    with matplotlib.rc_context(STYLE):
        figure, axes = new_figure(1, 2, 11.0, 4.4)
        for axis, (label, _) in zip(axes[0], points):
            end_labels = []
            for color, (field, component) in zip(CATEGORICAL, SWEPT_COMPONENTS):
                curve = data[(data["operating_point"] == label) & (data["component"] == component)]
                y = plotted(curve, "thrust_kN")
                axis.plot(curve["efficiency"], y, color=color)
                end_labels.append((curve["efficiency"].to_numpy(), y, component))
                eta0 = getattr(default, field)
                axis.plot(
                    eta0,
                    _thrust_kN(**settings[label], **{field: eta0}),
                    marker="o",
                    color=color,
                    markeredgecolor=SURFACE,
                    markeredgewidth=1.5,
                    linestyle="none",
                )
            axis.set(
                xlabel="Component isentropic efficiency [-]",
                ylabel="Thrust [kN]",
                xlim=(efficiencies[0], efficiencies[-1] + 0.06),
            )
            label_line_ends(axis, end_labels)
        axes[0][0].set_title(f"(a) {STATIC_POINT[0].capitalize()}")
        axes[0][1].set_title(f"(b) {CRUISE_POINT[0].capitalize()}")
        handles = [color_key(color, f"{component} ({field})") for color, (field, component) in zip(CATEGORICAL, SWEPT_COMPONENTS)]
        handles.append(style_key("default efficiency (SPEC 4.2)", marker="o"))
        legend_below(figure, handles, len(handles))

    rankings = {}
    for label, _ in points:
        rows = sensitivity[sensitivity["operating_point"] == label]
        rankings[label] = {
            "range": list(rows.sort_values("thrust_range_kN", ascending=False)["component"]),
            "slope": list(rows.sort_values("slope_kN_per_point", ascending=False)["component"]),
        }
    static_rows = sensitivity[sensitivity["operating_point"] == STATIC_POINT[0]].set_index("component")
    cruise_rows = sensitivity[sensitivity["operating_point"] == CRUISE_POINT[0]].set_index("component")
    static_rank = rankings[STATIC_POINT[0]]
    cruise_rank = rankings[CRUISE_POINT[0]]["range"]
    most = static_rank["range"][0]
    cruise_values = ", ".join(f"{cruise_rows.loc[c, 'thrust_range_kN']:.1f} kN for the {c}" for c in cruise_rank)
    if cruise_rank == static_rank["range"]:
        cruise_sentence = f"The ranking is the same at cruise (panel b: {cruise_values}). "
    else:
        cruise_sentence = f"At cruise (panel b) the order changes: {cruise_values}. "
        if cruise_rank[0] == "nozzle":
            cruise_sentence += (
                "Ram compression gives the nozzle a much larger pressure ratio in flight, so the jet speed depends "
                "less on how much pressure the compressor and turbine leave at station 5, while the nozzle "
                "efficiency still scales the whole enthalpy drop to the jet. "
            )
    slope_text = ", ".join(
        f"{component} {static_rows.loc[component, 'slope_kN_per_point']:.2f} kN" for component in static_rank["slope"]
    )
    if static_rank["slope"] == static_rank["range"]:
        slope_sentence = f"The local slopes at the default efficiencies rank the same way (per 0.01 gain: {slope_text})."
    else:
        slope_sentence = (
            f"Near the defaults the order differs, because each component starts at a different efficiency "
            f"(per 0.01 gain: {slope_text})."
        )
    summary = (
        "Thrust rises with every component efficiency (others at their defaults). Over 0.7 to 1.0, static thrust "
        + "changes by "
        + ", ".join(f"{static_rows.loc[c, 'thrust_range_kN']:.1f} kN for the {c}" for c in static_rank["range"])
        + f", so in the static test the {most} matters most. {slope_sentence} "
        + "A less efficient compressor needs more work and delivers hotter air; the turbine must then extract "
        "more, which drops the pressure left for the nozzle, so a compressor loss is paid twice. Turbine losses "
        "act only through that pressure drop, and nozzle losses reduce the jet kinetic energy directly. "
        + cruise_sentence
    ).strip()
    return Investigation(
        number=3,
        key="inv3_component_efficiency",
        title="Component efficiency sensitivity",
        data={"": data, "sensitivity": sensitivity},
        figure=figure,
        settings="m_dot_a = 50 kg/s, r_p = 12, T4 = 1400 K; one efficiency varied at a time, the others at SPEC 4.2 defaults (eta_c 0.85, eta_t 0.88, eta_n 0.95). Cruise uses a fixed air mass flow.",
        summary=summary,
        facts={"rankings": rankings, "most_important": most, "cruise_most_important": cruise_rank[0]},
    )


# --- 4. Flight condition effects ------------------------------------------------------


def flight_condition_effects(altitudes=ALTITUDE_SWEEP, speeds=FLIGHT_SPEEDS, speed_sweep=SPEED_SWEEP):
    """SPEC 9.4: thrust and TSFC vs altitude for several speeds; efficiencies vs speed.

    The air flow follows ambient density (scale_mass_flow_with_density) so that
    altitude affects thrust the way it does for a real engine of fixed size.

    Inputs:
        altitudes: altitude grid [m].
        speeds: flight speeds for the altitude curves [m/s].
        speed_sweep: flight-speed grid for the efficiency panel [m/s].
    Output:
        Investigation.
    Equation:
        eta_o = eta_th*eta_p (from SPEC 4.6 definitions).
    """
    altitude_data = sweep(
        [{"V0_m_s": V0, "altitude_m": float(h)} for V0 in speeds for h in altitudes],
        lambda record: EngineInputs(altitude=record["altitude_m"], V0=record["V0_m_s"], scale_mass_flow_with_density=True),
    )
    speed_data = sweep(
        [{"altitude_m": CRUISE_ALTITUDE, "V0_m_s": float(V0)} for V0 in speed_sweep],
        lambda record: EngineInputs(altitude=record["altitude_m"], V0=record["V0_m_s"], scale_mass_flow_with_density=True),
    )

    colors = ramp(len(speeds))
    with matplotlib.rc_context(STYLE):
        figure, axes = new_figure(1, 3, 14.0, 4.6)
        thrust_axis, tsfc_axis, efficiency_axis = axes[0]
        altitude_km = altitudes / 1000.0
        for color, V0 in zip(colors, speeds):
            curve = altitude_data[altitude_data["V0_m_s"] == V0]
            thrust_axis.plot(altitude_km, plotted(curve, "thrust_kN"), color=color)
            tsfc_axis.plot(altitude_km, plotted(curve, "tsfc_g_per_kN_s"), color=color)
        for axis in (thrust_axis, tsfc_axis):
            axis.axvline(TROPOPAUSE / 1000.0, color=AXIS, linewidth=0.8)
            axis.set_xlabel("Altitude [km]")
        thrust_axis.annotate(
            "tropopause", (TROPOPAUSE / 1000.0, 0.97), xycoords=("data", "axes fraction"), xytext=(4, 0),
            textcoords="offset points", va="top", color=INK_MUTED,
        )
        thrust_axis.set(title="(a) Thrust (air flow follows density)", ylabel="Thrust [kN]")
        tsfc_axis.set(title="(b) TSFC", ylabel="TSFC [g/(kN*s)]")
        end_labels = []
        for color, (column, name) in zip(CATEGORICAL, (("eta_p", "propulsive"), ("eta_th", "thermal"), ("eta_o", "overall"))):
            y = plotted(speed_data, column)
            efficiency_axis.plot(speed_data["V0_m_s"], y, color=color, label=f"{name} ({column})")
            end_labels.append((speed_data["V0_m_s"].to_numpy(), y, name))
        efficiency_axis.set(
            title=f"(c) Efficiencies at {CRUISE_ALTITUDE / 1000.0:.0f} km",
            xlabel="Flight speed V0 [m/s]",
            ylabel="Efficiency [-]",
            xlim=(0, speed_sweep[-1] * 1.22),
            ylim=(0, None),
        )
        label_line_ends(efficiency_axis, end_labels)
        efficiency_axis.legend(loc="lower right")
        handles = [color_key(color, f"V0 = {V0:g} m/s") for color, V0 in zip(colors, speeds)]
        legend_below(figure, handles, len(handles))

    def row(V0, altitude):
        rows = altitude_data[(altitude_data["V0_m_s"] == V0) & np.isclose(altitude_data["altitude_m"], altitude)]
        return rows.iloc[0]

    def at(V0, altitude, column):
        return float(row(V0, altitude)[column])

    static_climb = identity_breakdown(row(0.0, 0.0), row(0.0, CRUISE_ALTITUDE))
    static_11 = 100.0 * at(0.0, CRUISE_ALTITUDE, "thrust_kN") / at(0.0, 0.0, "thrust_kN")
    static_15 = 100.0 * at(0.0, altitudes[-1], "thrust_kN") / at(0.0, 0.0, "thrust_kN")
    tsfc_static = _percent(at(0.0, CRUISE_ALTITUDE, "tsfc_g_per_kN_s"), at(0.0, 0.0, "tsfc_g_per_kN_s"))
    tsfc_fast = _percent(at(speeds[-1], CRUISE_ALTITUDE, "tsfc_g_per_kN_s"), at(speeds[-1], 0.0, "tsfc_g_per_kN_s"))
    first = speed_data[speed_data["V0_m_s"] >= EFFICIENCY_QUOTE_SPEED].iloc[0]
    last = speed_data.iloc[-1]
    fast_phrase = (
        f"is nearly unchanged ({tsfc_fast:+.1f} %)" if abs(tsfc_fast) < 1.0 else f"changes by {tsfc_fast:+.1f} %"
    )
    summary = (
        "With the air flow following ambient density, thrust falls steeply with altitude at every flight speed "
        f"(panel a): a static engine keeps {static_11:.0f} % of its sea-level thrust at 11 km and {static_15:.0f} % "
        f"at {altitudes[-1] / 1000.0:.0f} km, because a fixed engine swallows ever-thinner air. Colder air raises the "
        "cycle temperature ratio T4/T0, but that gain is far smaller than the lost mass flow, and above the "
        "tropopause the temperature is constant, so thrust follows density alone. Higher flight speed lowers "
        "thrust at every altitude, since the ram drag m_dot*V0 grows faster than the jet velocity, and raises "
        f"TSFC. With T4 and r_p fixed, TSFC changes little with altitude (panel b): it rises {tsfc_static:.1f} % from "
        f"sea level to 11 km for a static engine and {fast_phrase} at {speeds[-1]:g} m/s. The static-test identity "
        "TSFC = V6/(2*eta_th*LHV) explains the static rise: colder air raises the cycle temperature ratio T4/T0, "
        f"which speeds up the jet more than it improves the thermal efficiency ({_breakdown_text(static_climb)}, "
        "sea level to 11 km). The identity holds only at V0 = 0; in flight the ram drag changes the bookkeeping. "
        f"At 11 km (panel c), propulsive efficiency climbs from {first['eta_p']:.2f} at {first['V0_m_s']:.0f} m/s to "
        f"{last['eta_p']:.2f} at {last['V0_m_s']:.0f} m/s as the flight speed approaches the jet speed, thermal "
        f"efficiency rises slightly with ram compression ({first['eta_th']:.2f} to {last['eta_th']:.2f}), and overall "
        f"efficiency, their product, grows from {first['eta_o']:.2f} to {last['eta_o']:.2f}. Propulsive efficiency "
        "is undefined at V0 = 0 (static test)."
    )
    return Investigation(
        number=4,
        key="inv4_flight_conditions",
        title="Flight condition effects",
        data={"altitude": altitude_data, "speed": speed_data},
        figure=figure,
        settings="SPEC 4.2 defaults (r_p = 12, T4 = 1400 K), ISA day; m_dot_a = 50 kg/s at sea-level density, scaled with ambient density (scale_mass_flow_with_density on).",
        summary=summary,
        facts={"tsfc_static_percent": tsfc_static, "tsfc_fast_percent": tsfc_fast, "static_climb": static_climb},
    )


# --- 5. Hot vs cold day -----------------------------------------------------------------


def hot_cold_day(delta_T_values=DELTA_T_SWEEP, pressure_ratios=HOT_DAY_PRESSURE_RATIOS, T4=HOT_DAY_T4):
    """SPEC 9.5: thrust vs ambient temperature offset at a fixed T4 limit.

    Inputs:
        delta_T_values: hot/cold-day offsets [K].
        pressure_ratios: r_p values [-].
        T4: turbine inlet temperature held at the limit [K].
    Output:
        Investigation (fixed air mass flow, and air flow scaled with density).
    Equation: none beyond run_cycle.
    """
    records = [
        {"r_p": r_p, "air_flow": air_flow, "delta_T_amb_K": float(delta_T)}
        for r_p in pressure_ratios
        for air_flow in ("fixed", "density-scaled")
        for delta_T in delta_T_values
    ]
    data = sweep(
        records,
        lambda record: EngineInputs(
            r_p=record["r_p"],
            T4=T4,
            delta_T_amb=record["delta_T_amb_K"],
            scale_mass_flow_with_density=record["air_flow"] == "density-scaled",
        ),
    )

    colors = ramp(len(pressure_ratios))
    with matplotlib.rc_context(STYLE):
        figure, axes = new_figure(1, 2, 11.0, 4.4)
        thrust_axis, tsfc_axis = axes[0]
        for color, r_p in zip(colors, pressure_ratios):
            for air_flow, linestyle in (("fixed", "-"), ("density-scaled", (0, (5, 3)))):
                curve = data[(data["r_p"] == r_p) & (data["air_flow"] == air_flow)]
                thrust_axis.plot(curve["delta_T_amb_K"], plotted(curve, "thrust_kN"), color=color, linestyle=linestyle)
            curve = data[(data["r_p"] == r_p) & (data["air_flow"] == "fixed")]
            tsfc_axis.plot(curve["delta_T_amb_K"], plotted(curve, "tsfc_g_per_kN_s"), color=color)
        for axis in (thrust_axis, tsfc_axis):
            axis.axvline(0.0, color=AXIS, linewidth=0.8)
            axis.set_xlabel("Ambient temperature offset from ISA dT_amb [K]")
        thrust_axis.set(title="(a) Thrust", ylabel="Thrust [kN]")
        tsfc_axis.set(title="(b) TSFC (same for both air-flow settings)", ylabel="TSFC [g/(kN*s)]")
        handles = [color_key(color, f"r_p = {r_p:g}") for color, r_p in zip(colors, pressure_ratios)]
        handles += [style_key("fixed air mass flow"), style_key("air flow follows density", linestyle=(0, (5, 3)))]
        legend_below(figure, handles, len(handles))

    def change(r_p, air_flow, column, delta_T):
        curve = data[(data["r_p"] == r_p) & (data["air_flow"] == air_flow)]
        offsets = curve["delta_T_amb_K"].to_numpy()
        values = curve[column].to_numpy()
        return _percent(values[np.argmin(np.abs(offsets - delta_T))], values[np.argmin(np.abs(offsets))])

    hot, cold = delta_T_values[-1], delta_T_values[0]
    fixed_loss = [change(r_p, "fixed", "thrust_kN", hot) for r_p in pressure_ratios]
    scaled_loss = [change(r_p, "density-scaled", "thrust_kN", hot) for r_p in pressure_ratios]
    cold_gain = [change(r_p, "fixed", "thrust_kN", cold) for r_p in pressure_ratios]
    tsfc_hot = [change(r_p, "fixed", "tsfc_g_per_kN_s", hot) for r_p in pressure_ratios]
    grows = all(later < earlier for earlier, later in zip(fixed_loss, fixed_loss[1:]))
    reference = HOT_DAY_REFERENCE_PRESSURE_RATIO if HOT_DAY_REFERENCE_PRESSURE_RATIO in pressure_ratios else pressure_ratios[0]
    reference_curve = data[(data["r_p"] == reference) & (data["air_flow"] == "fixed")]
    offsets = reference_curve["delta_T_amb_K"].to_numpy()
    hot_day = identity_breakdown(
        reference_curve.iloc[int(np.argmin(np.abs(offsets)))], reference_curve.iloc[int(np.argmin(np.abs(offsets - hot)))]
    )
    direction = "falls slightly" if max(tsfc_hot) < 0 else "rises" if min(tsfc_hot) > 0 else "changes"
    jet_versus_efficiency = (
        "the jet slows down more than the thermal efficiency drops"
        if hot_day["V6"] < hot_day["eta_th"]
        else "the thermal efficiency drops more than the jet slows down"
    )
    tsfc_sentence = (
        f"TSFC {direction} on hot days ({_span(tsfc_hot, '+.1f')} % at +{hot:.0f} K, panel b). By the static-test "
        f"identity TSFC = V6/(2*eta_th*LHV), this is because {jet_versus_efficiency}: at r_p = {reference:g}, "
        f"{_breakdown_text(hot_day)}. A hot day lowers the cycle temperature ratio T4/T0, the mirror image of "
        "climbing to altitude in investigation 4. "
    )
    summary = (
        f"With T4 held at the {T4:.0f} K blade limit, a hot day costs thrust at every pressure ratio (panel a). A "
        f"+{hot:.0f} K day cuts static thrust by {_span([-x for x in fixed_loss], '.1f')} % with a fixed air mass "
        f"flow, and by {_span([-x for x in scaled_loss], '.1f')} % when the air flow follows density (dashed), "
        f"while a {cold:.0f} K day gains {_span(cold_gain, '.1f')} %. Hotter inlet air needs more compressor work "
        "(w_c is proportional to T2) and leaves the compressor hotter, so with T4 capped less heat can be added and "
        "the turbine takes a larger share of the hot-gas enthalpy, leaving less for the jet; warm air is also less "
        "dense, so less of it passes through the same engine. "
        + (
            f"The loss grows with pressure ratio ({', '.join(f'{-x:.1f} % at r_p = {r:g}' for x, r in zip(fixed_loss, pressure_ratios))}, fixed air flow), because compressor work scales with T0 times a factor that grows with r_p. "
            if grows
            else ""
        )
        + tsfc_sentence
        + "The thrust loss is why hot days limit takeoff weight."
    )
    return Investigation(
        number=5,
        key="inv5_hot_cold_day",
        title="Hot vs cold day",
        data={"": data},
        figure=figure,
        settings=f"Static, sea level, T4 = {T4:.0f} K (blade limit), SPEC 4.2 default efficiencies; m_dot_a = 50 kg/s fixed, or scaled with ambient density.",
        summary=summary,
        facts={
            "fixed_loss": fixed_loss,
            "scaled_loss": scaled_loss,
            "cold_gain": cold_gain,
            "tsfc_hot": tsfc_hot,
            "hot_day_breakdown": hot_day,
        },
    )


# --- 6. Gas model comparison -------------------------------------------------------------


def gas_model_comparison(pressure_ratios=PRESSURE_RATIOS, T4_values=CARPET_T4):
    """SPEC 9.6: percent difference of the two-gas model from the cold-air standard.

    Inputs:
        pressure_ratios: r_p grid [-].
        T4_values: turbine inlet temperatures [K].
    Output:
        Investigation.
    Equation:
        difference = 100*(two_gas/cold_air - 1) [%].
    """
    rows = []
    for T4 in T4_values:
        for r_p in pressure_ratios:
            cold = run_cycle(EngineInputs(T4=T4, r_p=float(r_p)))
            hot = run_cycle(EngineInputs(T4=T4, r_p=float(r_p), gas_model="two_gas"))
            valid = cold.valid and hot.valid
            cold_row, hot_row = cycle_row(cold), cycle_row(hot)
            rows.append(
                {
                    "T4_K": T4,
                    "r_p": float(r_p),
                    "valid": valid,
                    "thrust_cold_air_kN": cold_row["thrust_kN"],
                    "thrust_two_gas_kN": hot_row["thrust_kN"],
                    "tsfc_cold_air_g_per_kN_s": cold_row["tsfc_g_per_kN_s"],
                    "tsfc_two_gas_g_per_kN_s": hot_row["tsfc_g_per_kN_s"],
                    "fuel_cold_air_kg_s": cold_row["m_dot_f_kg_s"],
                    "fuel_two_gas_kg_s": hot_row["m_dot_f_kg_s"],
                    "thrust_difference_percent": _percent(hot_row["thrust_kN"], cold_row["thrust_kN"]) if valid else math.nan,
                    "tsfc_difference_percent": _percent(hot_row["tsfc_g_per_kN_s"], cold_row["tsfc_g_per_kN_s"]) if valid else math.nan,
                    "fuel_difference_percent": _percent(hot_row["m_dot_f_kg_s"], cold_row["m_dot_f_kg_s"]) if valid else math.nan,
                }
            )
    data = pd.DataFrame(rows)

    colors = ramp(len(T4_values))
    with matplotlib.rc_context(STYLE):
        figure, axes = new_figure(1, 2, 11.0, 4.4)
        thrust_axis, tsfc_axis = axes[0]
        for color, T4 in zip(colors, T4_values):
            curve = data[data["T4_K"] == T4]
            thrust_axis.plot(curve["r_p"], plotted(curve, "thrust_difference_percent"), color=color)
            tsfc_axis.plot(curve["r_p"], plotted(curve, "tsfc_difference_percent"), color=color)
        for axis, quantity in ((thrust_axis, "thrust"), (tsfc_axis, "TSFC")):
            axis.axhline(0.0, color=AXIS, linewidth=0.8)
            axis.set(xlabel="Compressor pressure ratio r_p [-]", ylabel=f"Two-gas vs cold-air {quantity} [%]", xlim=(0, pressure_ratios[-1]))
        thrust_axis.set_title("(a) Thrust difference")
        tsfc_axis.set_title("(b) TSFC difference")
        handles = [color_key(color, f"T4 = {T4:.0f} K") for color, T4 in zip(colors, T4_values)]
        legend_below(figure, handles, len(handles))

    valid = data[data["valid"]]
    low_T4, high_T4 = T4_values[0], T4_values[-1]
    at_top = valid[np.isclose(valid["r_p"], pressure_ratios[-1])].set_index("T4_K")
    summary = (
        "The two-gas model gives the combustion products cp = 1.148 kJ/(kg*K) and k = 1.333 instead of air values. "
        f"It predicts {_span(valid['thrust_difference_percent'], '.1f')} % more thrust and "
        f"{_span(valid['tsfc_difference_percent'], '.1f')} % higher TSFC than the cold-air standard over r_p = "
        f"{pressure_ratios[0]:g} to {pressure_ratios[-1]:g} and T4 = {low_T4:.0f} to {high_T4:.0f} K. A hot gas with "
        "a larger cp holds more enthalpy per kelvin, so the turbine drives the compressor with a smaller temperature "
        "drop and leaves a hotter, higher-pressure gas for the nozzle. Heating that higher-cp gas to the same T4 "
        f"also takes more fuel ({_span(valid['fuel_difference_percent'], '.1f')} % more), and the fuel rises faster "
        "than the thrust. The thrust gap widens with pressure ratio and is largest at low T4 "
        f"({at_top.loc[low_T4, 'thrust_difference_percent']:.1f} % at {low_T4:.0f} K vs "
        f"{at_top.loc[high_T4, 'thrust_difference_percent']:.1f} % at {high_T4:.0f} K, r_p = {pressure_ratios[-1]:g}), "
        "where the engine runs closer to its no-thrust limit and a small enthalpy difference is a large share of the "
        "jet energy. The cold-air standard captures the trends but understates fuel consumption."
    )
    return Investigation(
        number=6,
        key="inv6_gas_model",
        title="Gas model comparison",
        data={"": data},
        figure=figure,
        settings="Static, sea level, m_dot_a = 50 kg/s, SPEC 4.2 default efficiencies, fuel mass included.",
        summary=summary,
        facts={},
    )


# --- 7. Spool-up response ------------------------------------------------------------------


def rise_time(t, thrust, step_time, target):
    """Return the time after a throttle step at which thrust first reaches a target.

    Inputs:
        t: time samples [s].
        thrust: thrust samples [N].
        step_time: time of the throttle step [s].
        target: thrust to reach [N].
    Output:
        Rise time [s] after the step, or NaN if the target is not reached.
    """
    reached = np.flatnonzero((t >= step_time) & (thrust >= target))
    return float(t[reached[0]] - step_time) if reached.size else math.nan


def spool_up_response(taus=SPOOL_TAUS):
    """SPEC 9.7: quasi-steady time histories of the scripted idle -> max -> cruise run.

    Inputs:
        taus: spool time constants [s].
    Output:
        Investigation.
    Equation:
        dT4/dt = (T4_cmd - T4)/tau, integrated with RK45; each instant is a steady cycle.
    """
    design = EngineInputs()
    frames = []
    for tau in taus:
        history = simulate_rk45(design, SCRIPTED_THROTTLE_SCHEDULE, SCRIPTED_DURATION, tau=tau)
        frames.append(
            pd.DataFrame(
                {
                    "tau_s": tau,
                    "t_s": history.t,
                    "throttle": history.throttle,
                    "T4_cmd_K": history.T4_cmd,
                    "T4_K": history.T4,
                    "m_dot_a_kg_s": history.m_dot_a,
                    "m_dot_f_kg_s": history.m_dot_f,
                    "thrust_kN": history.thrust / N_PER_KN,
                    "valid": history.valid,
                }
            )
        )
    data = pd.concat(frames, ignore_index=True)

    step_time = SCRIPTED_THROTTLE_SCHEDULE[1][0]
    cutback_time = SCRIPTED_THROTTLE_SCHEDULE[2][0]
    idle_thrust = float(data["thrust_kN"].iloc[0])
    max_thrust = run_cycle(design).performance.thrust / N_PER_KN  # steady thrust at full throttle
    target = idle_thrust + RISE_FRACTION * (max_thrust - idle_thrust)
    rise = {}
    for tau in taus:
        curve = data[(data["tau_s"] == tau) & (data["t_s"] < cutback_time)]
        rise[tau] = rise_time(curve["t_s"].to_numpy(), curve["thrust_kN"].to_numpy(), step_time, target)

    colors = ramp(len(taus))
    with matplotlib.rc_context(STYLE):
        figure, axes = new_figure(2, 2, 11.0, 7.4)
        panels = (
            ("T4_K", "(a) Turbine inlet temperature", "T4 [K]"),
            ("m_dot_a_kg_s", "(b) Air mass flow", "m_dot_a [kg/s]"),
            ("m_dot_f_kg_s", "(c) Fuel mass flow", "m_dot_f [kg/s]"),
            ("thrust_kN", "(d) Thrust", "Thrust [kN]"),
        )
        first = data[data["tau_s"] == taus[0]]
        for axis, (column, title, ylabel) in zip(axes.flat, panels):
            if column == "T4_K":
                axis.plot(first["t_s"], first["T4_cmd_K"], color=INK_MUTED, linewidth=1.0, drawstyle="steps-post")
            for color, tau in zip(colors, taus):
                curve = data[data["tau_s"] == tau]
                axis.plot(curve["t_s"], curve[column], color=color)
            for change_time in (step_time, cutback_time):
                axis.axvline(change_time, color=AXIS, linewidth=0.8)
            axis.set(title=title, xlabel="Time [s]", ylabel=ylabel, xlim=(0, SCRIPTED_DURATION))
        handles = [color_key(color, f"tau = {tau:g} s") for color, tau in zip(colors, taus)]
        handles.append(Line2D([], [], color=INK_MUTED, linewidth=1.0, label="commanded T4"))
        legend_below(figure, handles, len(handles))

    reached = {tau: value for tau, value in rise.items() if not math.isnan(value)}
    missed = [tau for tau, value in rise.items() if math.isnan(value)]
    rise_text = " and ".join(f"{value:.2f} s for tau = {tau:g} s" for tau, value in reached.items())
    missed_text = (
        f"; with tau = {', '.join(f'{tau:g}' for tau in missed)} s it is not reached before the cut-back at "
        f"{cutback_time:g} s" if missed else ""
    )
    summary = (
        f"After the throttle step from idle to maximum at t = {step_time:g} s, T4 follows the command as a "
        "first-order lag (panel a): it covers 63 % of the step in one time constant and 95 % in three. Air flow "
        "follows T4 through the spool schedule (panel b), and fuel flow and thrust follow both (panels c and d) "
        f"with no overshoot, because the model is first order. Thrust reaches {100 * RISE_FRACTION:.0f} % of its "
        f"rise ({target:.1f} kN) after {rise_text}{missed_text}. When the throttle is pulled back to "
        f"{SCRIPTED_THROTTLE_SCHEDULE[2][1]:.0%} at {cutback_time:g} s, the engine settles toward cruise the same way. "
        "The response is quasi-steady: each instant is a steady SSSF cycle at the current T4 and air flow, so the "
        "time constant stands in for rotor inertia rather than modeling it."
    )
    return Investigation(
        number=7,
        key="inv7_spool_up",
        title="Spool-up response",
        data={"": data},
        figure=figure,
        settings=f"SPEC 4.2 defaults at full throttle (T4 max = 1400 K, m_dot_design = 50 kg/s); idle T4 = 900 K; throttle schedule {', '.join(f'{th:.0%} at {t:g} s' for t, th in SCRIPTED_THROTTLE_SCHEDULE)}; RK45.",
        summary=summary,
        facts={"rise_time": rise},
    )


# --- Running and writing ---------------------------------------------------------------------

INVESTIGATIONS = (
    pressure_ratio_effect,
    turbine_inlet_temperature_effect,
    component_efficiency_sensitivity,
    flight_condition_effects,
    hot_cold_day,
    gas_model_comparison,
    spool_up_response,
)


def run_all_investigations():
    """Run every SPEC Section 9 investigation without writing files.

    Output:
        List of Investigation, in SPEC order.
    """
    return [investigation() for investigation in INVESTIGATIONS]


def csv_name(investigation, suffix):
    """Return the CSV file name for one of an investigation's tables."""
    return f"{investigation.key}_{suffix}.csv" if suffix else f"{investigation.key}.csv"


def save_investigation(investigation, directory=DEFAULT_OUTPUT_DIRECTORY):
    """Write an investigation's PNG (300 dpi) and CSV files (offline use only).

    Inputs:
        investigation: Investigation.
        directory: output folder, created if needed.
    Output:
        List of paths written.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    figure_path = directory / f"{investigation.key}.png"
    investigation.figure.savefig(figure_path, dpi=FIGURE_DPI)
    paths = [figure_path]
    for suffix, frame in investigation.data.items():
        path = directory / csv_name(investigation, suffix)
        frame.to_csv(path, index=False, float_format="%.10g")
        paths.append(path)
    return paths


def format_summary(investigations):
    """Return results/investigations_summary.md as Markdown text.

    Input:
        investigations: list of Investigation.
    Output:
        Markdown string with one section and paragraph per investigation.
    """
    lines = [
        "# Investigations summary",
        "",
        f"Generated by `python -m analysis.investigations` on {date.today().isoformat()}. Unless a section says "
        "otherwise, the engine is at the SPEC 4.2 defaults: static, sea level, ISA day, m_dot_a = 50 kg/s, "
        "r_p = 12, T4 = 1400 K, eta_d 0.95, eta_c 0.85, eta_b 0.99, eta_t 0.88, eta_m 1.0, eta_n 0.95, cold-air "
        "standard, fuel mass included. Each figure's data is in the CSV file of the same name. Operating points "
        "where the engine cannot produce thrust (P5 <= P0) are left out of the plots and marked valid = False in "
        "the CSV files.",
        "",
    ]
    for investigation in investigations:
        files = ", ".join(f"`{csv_name(investigation, suffix)}`" for suffix in investigation.data)
        lines += [
            f"## {investigation.number}. {investigation.title}",
            "",
            f"![{investigation.title}]({investigation.key}.png)",
            "",
            investigation.summary,
            "",
            f"*Settings:* {investigation.settings} *Data:* {files}.",
            "",
        ]
    return "\n".join(lines)


def write_summary(investigations, directory=DEFAULT_OUTPUT_DIRECTORY):
    """Write investigations_summary.md (offline use only).

    Inputs:
        investigations: list of Investigation.
        directory: output folder, created if needed.
    Output:
        The path written.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / SUMMARY_FILENAME
    path.write_text(format_summary(investigations), encoding="utf-8")
    return path


def main(argv=None):
    """Command-line entry point: run every investigation and write its files.

    Input:
        argv: argument list, or None to read the command line.
    Output:
        Exit code 0.
    """
    parser = argparse.ArgumentParser(description="Run the SPEC Section 9 parameter investigations.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_DIRECTORY, help="output folder")
    arguments = parser.parse_args(argv)
    investigations = run_all_investigations()
    for investigation in investigations:
        paths = save_investigation(investigation, arguments.output)
        print(f"{investigation.number}. {investigation.title}: " + ", ".join(path.name for path in paths))
    print(f"Wrote {write_summary(investigations, arguments.output)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
