"""Figures and tables for the shared engine view (SPEC 8.2).

Builders only: each function returns a Plotly figure or a pandas table and never
calls Streamlit, so they can be tested directly. Temperatures are colored with the
fixed heat scale of ui/theme.py everywhere.
"""

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from thermo.engine import COMPONENT_NAMES, IDEAL_POINT_IDS, STATION_IDS
from ui import theme

N_PER_KN = 1000.0  # N/kN
SECONDS_PER_HOUR = 3600.0  # s/h

STATION_NAMES = {
    "0": "ambient freestream",
    "2": "compressor inlet",
    "3": "compressor exit",
    "4": "turbine inlet",
    "5": "turbine exit",
    "6": "nozzle exit",
}
IDEAL_FROM = {"3s": "2", "5s": "4", "6s": "5"}  # isentropic point -> its inlet station
COMPONENT_EFFICIENCY_SYMBOL = {
    "diffuser": "\u03b7_d",
    "compressor": "\u03b7_c",
    "combustor": "\u03b7_b",
    "turbine": "\u03b7_t",
    "nozzle": "\u03b7_n",
}

# Gauge ranges, scaled with the design air flow so a larger engine still fits.
THRUST_RANGE_PER_KG_S = 1.4  # kN per kg/s of design air flow
FUEL_RANGE_PER_KG_S = 0.05  # kg/s of fuel per kg/s of design air flow
PRESSURE_RATIO_RANGE = (0.0, 40.0)  # -
TSFC_RANGE = (0.0, 60.0)  # g/(kN*s)
T4_GAUGE_MIN = 800.0  # K
T4_GAUGE_HEADROOM = 150.0  # K above the blade limit
CAUTION_BAND = 50.0  # K below the blade limit (SPEC 7)
GAUGE_HEIGHT = 200  # px
DIAGRAM_HEIGHT = 430  # px
PATH_MARKER_SIZE = 5  # px
STATION_MARKER_SIZE = 14  # px
LOG_TICKS = (0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000)  # 1-2-5 ticks


def _finite(value):
    """Return True for a real, finite number."""
    return value is not None and not (isinstance(value, float) and math.isnan(value))


def format_value(value, spec, missing="n/a"):
    """Format a number for display, with None or NaN shown as `missing`."""
    return format(value, spec) if _finite(value) else missing


# --- Gauges -----------------------------------------------------------------------------------


def _nice_ceiling(value):
    """Round up to 1, 2 or 5 times a power of ten (a clean gauge end value)."""
    if value <= 0:
        return 1.0
    power = 10.0 ** math.floor(math.log10(value))
    for step in (1.0, 2.0, 5.0, 10.0):
        if value <= step * power:
            return step * power
    return 10.0 * power


def _gauge_title(title, unit, defined):
    """Return a gauge title with its unit in brackets, marking an undefined reading."""
    label = f"{title} [{unit}]" if unit else title
    return label if defined else f"{label}: n/a"


def gauge(title, value, value_range, unit, number_format, bar_color, steps=(), threshold=None):
    """Return one Plotly gauge.

    Inputs:
        title: label above the dial.
        value: reading, or None to show an empty dial.
        value_range: (low, high) of the dial.
        unit: unit shown in the title, e.g. "kN" ("" for none).
        number_format: d3 format for the number, e.g. ".1f".
        bar_color: color of the value bar.
        steps: Plotly gauge steps (colored bands).
        threshold: value marked with a line, or None.
    Output:
        go.Figure.
    """
    gauge_spec = {
        "axis": {"range": list(value_range), "tickcolor": theme.AXIS, "tickfont": {"color": theme.INK_MUTED, "size": 10}},
        "bar": {"color": bar_color, "thickness": 0.35},
        "bgcolor": theme.SURFACE_RAISED,
        "borderwidth": 0,
        "steps": list(steps),
    }
    if threshold is not None:
        gauge_spec["threshold"] = {"line": {"color": theme.STATUS_CRITICAL, "width": 3}, "thickness": 0.9, "value": threshold}
    defined = _finite(value)
    indicator = go.Indicator(
        mode="gauge+number" if defined else "gauge",  # no number when the reading is undefined
        value=value if defined else value_range[0],
        number={"valueformat": number_format, "font": {"color": theme.INK_PRIMARY, "size": 22}},
        title={"text": _gauge_title(title, unit, defined), "font": {"color": theme.INK_SECONDARY, "size": 13}},
        gauge=gauge_spec,
    )
    figure = go.Figure(indicator)
    figure.update_layout(theme.plotly_layout(height=GAUGE_HEIGHT, margin={"l": 25, "r": 25, "t": 45, "b": 10}))
    return figure


def gauges(design, result=None, ambient_T=None):
    """Return the five instrument gauges of SPEC 8.2.

    Inputs:
        design: EngineInputs (for the dial ranges and the blade limit).
        result: CycleResult of the running engine, or None when it is stopped.
        ambient_T: ambient temperature [K], shown on the T4 dial when stopped.
    Output:
        List of go.Figure: thrust, T4, fuel flow, pressure ratio, TSFC.
    """
    limit = design.T_blade_limit
    running = result is not None
    performance = result.performance if running else None
    T4 = result.stations["4"].T if running else ambient_T
    thrust_range = (0.0, _nice_ceiling(THRUST_RANGE_PER_KG_S * design.m_dot_a))
    fuel_range = (0.0, _nice_ceiling(FUEL_RANGE_PER_KG_S * design.m_dot_a))
    T4_range = (min(T4_GAUGE_MIN, T4 if _finite(T4) else T4_GAUGE_MIN), max(limit + T4_GAUGE_HEADROOM, 2100.0))
    tsfc = performance.tsfc_g_per_kN_s if running else None
    return [
        gauge("Thrust", performance.thrust / N_PER_KN if running else 0.0, thrust_range, "kN", ".1f", theme.SERIES[0]),
        gauge(
            "T4",
            T4,
            T4_range,
            "K",
            ".0f",
            theme.temperature_color(T4),
            steps=[
                {"range": [limit - CAUTION_BAND, limit], "color": "rgba(250, 178, 25, 0.35)"},
                {"range": [limit, T4_range[1]], "color": "rgba(208, 59, 59, 0.45)"},
            ],
            threshold=limit,
        ),
        gauge("Fuel flow", performance.m_dot_f if running else 0.0, fuel_range, "kg/s", ".3f", theme.SERIES[0]),
        gauge("Pressure ratio", design.r_p if running else 1.0, PRESSURE_RATIO_RANGE, "", ".1f", theme.SERIES[0]),
        gauge("TSFC", tsfc, TSFC_RANGE, "g/(kN s)", ".2f", theme.SERIES[0]),
    ]


# --- Thermodynamic diagrams -----------------------------------------------------------------------


def _station_hover(station_id, station):
    """Return the hover text for one station."""
    return (
        f"<b>Station {station_id}</b> ({STATION_NAMES[station_id]})<br>"
        f"T = {station.T:.1f} K<br>P = {station.P:.2f} kPa<br>s - s0 = {station.s:.4f} kJ/(kg K)<br>"
        f"v = {station.v:.4f} m^3/kg<br>V = {station.V:.1f} m/s<br>m_dot = {station.m_dot:.3f} kg/s"
    )


def _path_traces(result, x_name, y_name):
    """Return the process-path traces: a thin neutral line plus heat-colored points.

    Inputs:
        result: CycleResult.
        x_name, y_name: ProcessPath attributes for the axes ("s", "T", "v" or "P").
    Output:
        List of Plotly traces.
    """
    traces = []
    for index, component in enumerate(COMPONENT_NAMES):
        path = result.paths[component]
        if len(path.T) == 0:
            continue
        x, y = getattr(path, x_name), getattr(path, y_name)
        hover = [
            f"<b>{component}</b><br>T = {T:.1f} K<br>P = {P:.2f} kPa<br>s - s0 = {s:.4f} kJ/(kg K)<br>v = {v:.4f} m^3/kg"
            for T, P, s, v in zip(path.T, path.P, path.s, path.v)
        ]
        traces.append(
            go.Scatter(
                x=x, y=y, mode="lines", line={"color": theme.INK_MUTED, "width": 1.5}, hoverinfo="skip", showlegend=False
            )
        )
        traces.append(
            go.Scatter(
                x=x,
                y=y,
                mode="markers",
                name=component,
                marker={
                    "size": PATH_MARKER_SIZE,
                    "color": path.T,
                    "colorscale": theme.temperature_colorscale(),
                    "cmin": theme.TEMPERATURE_MIN,
                    "cmax": theme.TEMPERATURE_MAX,
                    "showscale": index == 0,
                    "colorbar": {
                        "title": {"text": "T [K]", "font": {"color": theme.INK_SECONDARY}},
                        "tickfont": {"color": theme.INK_SECONDARY},
                        "outlinewidth": 0,
                        "thickness": 12,
                    },
                },
                hovertext=hover,
                hoverinfo="text",
                showlegend=False,
            )
        )
    return traces


def _station_traces(result, x_name, y_name):
    """Return station markers with labels, and hollow ideal (isentropic) points."""
    stations = [(key, result.stations[key]) for key in STATION_IDS if _finite(result.stations[key].T)]
    station_trace = go.Scatter(
        x=[getattr(station, x_name) for _, station in stations],
        y=[getattr(station, y_name) for _, station in stations],
        mode="markers+text",
        text=[key for key, _ in stations],
        textposition="top left",
        textfont={"color": theme.INK_PRIMARY, "size": 13},
        marker={
            "size": STATION_MARKER_SIZE,
            "color": [station.T for _, station in stations],
            "colorscale": theme.temperature_colorscale(),
            "cmin": theme.TEMPERATURE_MIN,
            "cmax": theme.TEMPERATURE_MAX,
            "line": {"color": theme.SURFACE, "width": 2},
        },
        hovertext=[_station_hover(key, station) for key, station in stations],
        hoverinfo="text",
        name="stations",
        showlegend=True,
    )
    ideal = [(key, result.ideal_points[key]) for key in IDEAL_POINT_IDS if _finite(result.ideal_points[key].T)]
    ideal_trace = go.Scatter(
        x=[getattr(point, x_name) for _, point in ideal],
        y=[getattr(point, y_name) for _, point in ideal],
        mode="markers+text",
        text=[key for key, _ in ideal],
        textposition="bottom right",
        textfont={"color": theme.INK_SECONDARY, "size": 11},
        marker={"size": 10, "symbol": "circle-open", "color": theme.INK_SECONDARY, "line": {"width": 2}},
        hovertext=[
            f"<b>Ideal point {key}</b> (isentropic from station {IDEAL_FROM[key]})<br>T = {point.T:.1f} K<br>"
            f"P = {point.P:.2f} kPa<br>s - s0 = {point.s:.4f} kJ/(kg K)<br>v = {point.v:.4f} m^3/kg"
            for key, point in ideal
        ],
        hoverinfo="text",
        name="ideal points (3s, 5s, 6s)",
        showlegend=True,
    )
    return [station_trace, ideal_trace]


def _isentrope_guides(result):
    """Return dashed vertical guides from each inlet station to its ideal point on the T-s chart."""
    traces = []
    for key in IDEAL_POINT_IDS:
        point, inlet = result.ideal_points[key], result.stations[IDEAL_FROM[key]]
        if _finite(point.T) and _finite(inlet.T):
            traces.append(
                go.Scatter(
                    x=[inlet.s, point.s],
                    y=[inlet.T, point.T],
                    mode="lines",
                    line={"color": theme.INK_MUTED, "width": 1, "dash": "dot"},
                    hoverinfo="skip",
                    showlegend=False,
                )
            )
    return traces


def ts_diagram(result):
    """Return the T-s diagram with process paths, station labels and ideal points (SPEC 4.7).

    Input:
        result: CycleResult.
    Output:
        go.Figure.
    """
    figure = go.Figure(_isentrope_guides(result) + _path_traces(result, "s", "T") + _station_traces(result, "s", "T"))
    figure.update_layout(
        theme.plotly_layout(
            height=DIAGRAM_HEIGHT,
            title={"text": "T-s diagram", "font": {"color": theme.INK_PRIMARY, "size": 15}},
            legend={"orientation": "h", "y": -0.18, "font": {"color": theme.INK_SECONDARY}},
            hovermode="closest",
        )
    )
    figure.update_xaxes(title_text="Entropy relative to ambient, s - s0 [kJ/(kg K)]")
    figure.update_yaxes(title_text="Temperature T [K]")
    return figure


def _tick_text(values):
    """Return plain labels (no exponent notation) for log-axis ticks."""
    return [f"{value:g}" for value in values]


def pv_diagram(result):
    """Return the P-v diagram (log-log) with process paths, stations and ideal points (SPEC 4.7).

    Input:
        result: CycleResult.
    Output:
        go.Figure.
    """
    figure = go.Figure(_path_traces(result, "v", "P") + _station_traces(result, "v", "P"))
    figure.update_layout(
        theme.plotly_layout(
            height=DIAGRAM_HEIGHT,
            title={"text": "P-v diagram (log scales)", "font": {"color": theme.INK_PRIMARY, "size": 15}},
            legend={"orientation": "h", "y": -0.18, "font": {"color": theme.INK_SECONDARY}},
            hovermode="closest",
        )
    )
    figure.update_xaxes(title_text="Specific volume v [m^3/kg]", type="log", tickvals=LOG_TICKS, ticktext=_tick_text(LOG_TICKS))
    figure.update_yaxes(title_text="Pressure P [kPa]", type="log", tickvals=LOG_TICKS, ticktext=_tick_text(LOG_TICKS))
    return figure


# --- Tables -------------------------------------------------------------------------------------------

STATION_COLUMNS = {
    "T [K]": ".1f",
    "P [kPa]": ".2f",
    "s - s0 [kJ/(kg K)]": ".4f",
    "v [m\u00b3/kg]": ".4f",
    "V [m/s]": ".1f",
    "\u1e41 [kg/s]": ".3f",
}


def station_table(result):
    """Return the station property table: T, P, s, v, V and mass flow at every station.

    Input:
        result: CycleResult.
    Output:
        DataFrame indexed by station label.
    """
    rows = []
    for key in STATION_IDS:
        station = result.stations[key]
        rows.append(
            {
                "Station": f"{key}: {STATION_NAMES[key]}",
                "T [K]": station.T,
                "P [kPa]": station.P,
                "s - s0 [kJ/(kg K)]": station.s,
                "v [m\u00b3/kg]": station.v,
                "V [m/s]": station.V,
                "\u1e41 [kg/s]": station.m_dot,
            }
        )
    return pd.DataFrame(rows).set_index("Station")


def ideal_point_table(result):
    """Return the ideal (isentropic) comparison states 3s, 5s and 6s.

    Input:
        result: CycleResult.
    Output:
        DataFrame indexed by point label.
    """
    rows = [
        {
            "Point": f"{key}: isentropic from station {IDEAL_FROM[key]}",
            "T [K]": point.T,
            "P [kPa]": point.P,
            "s - s0 [kJ/(kg K)]": point.s,
            "v [m\u00b3/kg]": point.v,
        }
        for key, point in result.ideal_points.items()
    ]
    return pd.DataFrame(rows).set_index("Point")


def style_temperatures(table):
    """Return a Styler that colors each temperature cell with the heat scale.

    Input:
        table: DataFrame with a "T [K]" column.
    Output:
        pandas Styler with number formats applied.
    """

    def heat(value):
        background = theme.temperature_color(value)
        return f"background-color: {background}; color: {theme.readable_ink(background)}"

    formats = {column: f"{{:{spec}}}" for column, spec in STATION_COLUMNS.items() if column in table.columns}
    return table.style.format(formats, na_rep="n/a").map(heat, subset=["T [K]"])


def component_table(result):
    """Return the component performance table (SPEC 8.2).

    Input:
        result: CycleResult.
    Output:
        DataFrame indexed by device: work in or out, heat in [kJ/kg air], power and
        heat rate [kW], efficiency [-] and entropy generation [kJ/(kg K)].
    """
    rows = []
    for name in COMPONENT_NAMES:
        component = result.components[name]
        rows.append(
            {
                "Device": name,
                "Work in [kJ/kg]": component.work if name == "compressor" else 0.0,
                "Work out [kJ/kg]": component.work if name == "turbine" else 0.0,
                "Heat in [kJ/kg]": component.heat,
                "Power [kW]": component.power,
                "Heat rate [kW]": component.heat_rate,
                "Efficiency": f"{COMPONENT_EFFICIENCY_SYMBOL[name]} = {component.efficiency:.3f}",
                "s_gen [kJ/(kg K)]": format_value(
                    component.s_gen, ".3e", "n/a (heat addition)" if name == "combustor" else "n/a"
                ),
            }
        )
    return pd.DataFrame(rows).set_index("Device")


def style_component_table(table):
    """Return a Styler with number formats for component_table()."""
    numeric = ["Work in [kJ/kg]", "Work out [kJ/kg]", "Heat in [kJ/kg]", "Power [kW]", "Heat rate [kW]"]
    return table.style.format({column: "{:,.1f}" for column in numeric})


def performance_summary(result):
    """Return the headline performance numbers as (label, value text, help text) rows.

    Input:
        result: CycleResult.
    Output:
        List of tuples for st.metric.
    """
    performance = result.performance
    static = result.inputs.V0 == 0.0
    eta_p = "N/A (static test)" if static else format_value(performance.eta_p, ".3f")
    return [
        ("Thrust", f"{format_value(performance.thrust / N_PER_KN, ',.2f')} kN", "F = m_dot_a*[(1 + f)*V6 - V0]"),
        ("Specific thrust", f"{format_value(performance.specific_thrust, ',.1f')} N*s/kg", "F/m_dot_a"),
        ("Fuel flow", f"{format_value(performance.m_dot_f, '.4f')} kg/s", "m_dot_f = f*m_dot_a"),
        (
            "TSFC",
            f"{format_value(performance.tsfc_g_per_kN_s, '.2f')} g/(kN*s)",
            f"m_dot_f/F = {format_value(performance.tsfc_kg_per_N_h, '.4f')} kg/(N*h)",
        ),
        ("Thermal efficiency", format_value(performance.eta_th, ".3f"), "eta_th = dKE/(m_dot_f*LHV)"),
        ("Propulsive efficiency", eta_p, "eta_p = F*V0/dKE; undefined when V0 = 0"),
        (
            "Overall efficiency",
            "0 (static test)" if static else format_value(performance.eta_o, ".3f"),
            "eta_o = F*V0/(m_dot_f*LHV); zero when V0 = 0",
        ),
        ("Heat input", f"{format_value(performance.heat_input_rate, ',.0f')} kW", "Q_in = m_dot_f*eta_b*LHV"),
    ]


def balance_rows(result):
    """Return the live mass and energy conservation check as table rows.

    Input:
        result: CycleResult.
    Output:
        DataFrame: quantity, inflow, outflow, residual.
    """
    balances = result.balances
    m_in = result.m_dot_a + (result.m_dot_f if result.inputs.include_fuel_mass else 0.0)
    rows = [
        {
            "Balance": "Mass [kg/s]",
            "In": m_in,
            "Out": result.m_dot_out,
            "Relative residual": balances.mass_relative,
        },
        {
            "Balance": "Energy [kW] (incl. shaft loss)",
            "In": balances.energy_in,
            "Out": balances.energy_out,
            "Relative residual": balances.energy_relative,
        },
    ]
    return pd.DataFrame(rows).set_index("Balance")


def style_balance_rows(table):
    """Return a Styler with number formats for balance_rows()."""
    return table.style.format({"In": "{:,.4f}", "Out": "{:,.4f}", "Relative residual": "{:.2e}"}, na_rep="n/a")


def finite_result(result):
    """Return True when run_cycle produced numbers (not the all-NaN result for uncomputable inputs)."""
    return bool(np.isfinite(result.stations["4"].T))
