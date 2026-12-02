"""Figures and tables for the shared engine view (SPEC 8.2 and 8.4).

Builders only: each function returns a Plotly figure or a pandas table and never
calls Streamlit, so they can be tested directly. Temperatures are colored with the
fixed heat scale of ui/theme.py everywhere.
"""

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from thermo.engine import COMPONENT_NAMES, IDEAL_POINT_IDS, STATION_IDS
from thermo.gas import gas_properties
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

DIAGRAM_HEIGHT = 430  # px
PATH_MARKER_SIZE = 5  # px
HIGHLIGHT_LINE_WIDTH = 4.0  # px, the emphasized process on a part page (SPEC 15.3)
HIGHLIGHT_MARKER_SCALE = 1.6  # -, its markers are this much larger
FADED_OPACITY = 0.25  # -, opacity of the other processes
WHAT_IF_HEIGHT = 340  # px
STATION_MARKER_SIZE = 14  # px
LOG_TICKS = (0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000)  # 1-2-5 ticks


def _finite(value):
    """Return True for a real, finite number."""
    return value is not None and not (isinstance(value, float) and math.isnan(value))


def format_value(value, spec, missing="n/a"):
    """Format a number for display, with None or NaN shown as `missing`."""
    return format(value, spec) if _finite(value) else missing


# --- Thermodynamic diagrams -----------------------------------------------------------------------


def _station_hover(station_id, station):
    """Return the hover text for one station."""
    return (
        f"<b>Station {station_id}</b> ({STATION_NAMES[station_id]})<br>"
        f"T = {station.T:.1f} K<br>P = {station.P:.2f} kPa<br>s - s0 = {station.s:.4f} kJ/(kg K)<br>"
        f"v = {station.v:.4f} m^3/kg<br>V = {station.V:.1f} m/s<br>m_dot = {station.m_dot:.3f} kg/s"
    )


def _path_traces(result, x_name, y_name, highlight=None):
    """Return the process-path traces: a thin neutral line plus heat-colored points.

    Inputs:
        result: CycleResult.
        x_name, y_name: ProcessPath attributes for the axes ("s", "T", "v" or "P").
        highlight: a component name to emphasize (the others fade), or None.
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
        emphasized = highlight == component
        faded = highlight is not None and not emphasized
        traces.append(
            go.Scatter(
                x=x, y=y, mode="lines", hoverinfo="skip", showlegend=False,
                line={"color": theme.INK_PRIMARY if emphasized else theme.INK_MUTED,
                      "width": HIGHLIGHT_LINE_WIDTH if emphasized else 1.5},
                opacity=FADED_OPACITY if faded else 1.0,
            )
        )
        traces.append(
            go.Scatter(
                x=x,
                y=y,
                mode="markers",
                name=component,
                opacity=FADED_OPACITY if faded else 1.0,
                marker={
                    "size": PATH_MARKER_SIZE * (HIGHLIGHT_MARKER_SCALE if emphasized else 1),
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


def ts_diagram(result, highlight=None):
    """Return the T-s diagram with process paths, station labels and ideal points (SPEC 4.7).

    Inputs:
        result: CycleResult.
        highlight: component name whose process is emphasized (SPEC 15.3), or None.
    Output:
        go.Figure.
    """
    figure = go.Figure(_isentrope_guides(result) + _path_traces(result, "s", "T", highlight)
                       + _station_traces(result, "s", "T"))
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


# --- Energy flow (Sankey) ---------------------------------------------------------------------------

ENERGY_COLORS = {  # by meaning, not status: heat chain warm, shaft work cool, useful jet aqua, losses gray
    "heat": theme.SERIES[1],
    "work": theme.SERIES[0],
    "jet": theme.SERIES[2],
    "loss": theme.INK_MUTED,
}
SANKEY_HEIGHT = 400  # px
SANKEY_DESCRIPTIONS = {
    "Fuel energy": "chemical energy of the fuel, m_dot_f*LHV",
    "Heat added": "released in the combustor, m_dot_f*eta_b*LHV",
    "Combustion loss": "unburned fuel, m_dot_f*(1 - eta_b)*LHV",
    "Compressor work": "put into the air by the compressor, m_dot_a*w_c (supplied by the turbine)",
    "Hot gas": "energy of the gas above the inlet air, before the turbine",
    "Back to compressor": "turbine work that drives the compressor, m_dot_a*w_c (circulates)",
    "Shaft loss": "bearing and shaft friction, m_dot_a*w_c*(1/eta_m - 1)",
    "Jet kinetic energy": "useful output: 0.5*(m_dot_e*V6^2 - m_dot_a*V0^2)",
    "Exhaust heat": "heat rejected with the exhaust, m_dot_e*h6 - m_dot_a*h0",
}
SANKEY_MIN_FLOW = 1e-6  # kW, links smaller than this are left out


def energy_flows(result):
    """Return the engine's energy flows for the Sankey diagram (SPEC 8.2).

    Input:
        result: CycleResult.
    Output:
        dict of flows [kW]: fuel, heat_added, combustion_loss, compressor_work,
        turbine_work, shaft_loss, jet_kinetic, exhaust_heat, and residual =
        heat_added - (jet_kinetic + exhaust_heat + shaft_loss), which is zero to
        round-off because the whole-engine energy balance closes.
    Equations:
        fuel = m_dot_f*LHV; heat_added = m_dot_f*eta_b*LHV
        compressor_work = m_dot_a*w_c (supplied by the turbine, returned to the flow)
        turbine_work = m_dot_a*w_t = compressor_work/eta_m
        jet_kinetic = 0.5*(m_dot_e*V6^2 - m_dot_a*V0^2)/1000
        exhaust_heat = m_dot_e*cp_h*T6 - m_dot_a*cp_c*T0 (exhaust enthalpy above the inlet air)
    """
    inputs = result.inputs
    performance = result.performance
    gas_cold, gas_hot = gas_properties(inputs.gas_model)
    s0, s6 = result.stations["0"], result.stations["6"]
    fuel = result.m_dot_f * inputs.LHV  # m_dot_f*LHV [kW]
    heat_added = performance.heat_input_rate  # m_dot_f*eta_b*LHV [kW]
    compressor_work = performance.compressor_power  # m_dot_a*w_c [kW]
    turbine_work = performance.turbine_power  # m_dot_a*w_t [kW]
    shaft_loss = turbine_work - compressor_work  # W_t - W_c [kW]
    jet_kinetic = performance.delta_KE_rate  # 0.5*(m_e*V6^2 - m_a*V0^2) [kW]
    exhaust_heat = s6.m_dot * gas_hot.cp * s6.T - s0.m_dot * gas_cold.cp * s0.T  # m_e*h6 - m_a*h0 [kW]
    return {
        "fuel": fuel,
        "heat_added": heat_added,
        "combustion_loss": fuel - heat_added,
        "compressor_work": compressor_work,
        "turbine_work": turbine_work,
        "shaft_loss": shaft_loss,
        "jet_kinetic": jet_kinetic,
        "exhaust_heat": exhaust_heat,
        "residual": heat_added - (jet_kinetic + exhaust_heat + shaft_loss),
    }


def sankey_diagram(result):
    """Return the energy-flow Sankey diagram, or None when a flow is negative or undefined.

    The turbine takes work out of the hot gas and the compressor puts it back into the
    air, so this work circulates. The diagram shows it twice with the same power: as
    "Compressor work" entering the gas and "Back to compressor" leaving it. The rest of
    the turbine work is the shaft loss. Hover a node for its definition.

    Input:
        result: CycleResult.
    Output:
        go.Figure, or None (for example when the engine produces drag, so the jet
        kinetic-energy gain is negative).
    """
    flows = energy_flows(result)
    links = [  # (source, target, value [kW], color key)
        ("Fuel energy", "Heat added", flows["heat_added"], "heat"),
        ("Fuel energy", "Combustion loss", flows["combustion_loss"], "loss"),
        ("Heat added", "Hot gas", flows["heat_added"], "heat"),
        ("Compressor work", "Hot gas", flows["compressor_work"], "work"),
        ("Hot gas", "Back to compressor", flows["compressor_work"], "work"),
        ("Hot gas", "Shaft loss", flows["shaft_loss"], "loss"),
        ("Hot gas", "Jet kinetic energy", flows["jet_kinetic"], "jet"),
        ("Hot gas", "Exhaust heat", flows["exhaust_heat"], "loss"),
    ]
    if not all(math.isfinite(value) and value > -SANKEY_MIN_FLOW for _, _, value, _ in links):
        return None
    links = [link for link in links if link[2] > SANKEY_MIN_FLOW]
    names = []
    for source, target, _, _ in links:
        for name in (source, target):
            if name not in names:
                names.append(name)
    kind = {"Fuel energy": "heat", "Compressor work": "work"}
    kind.update({target: color for _, target, _, color in links})
    inflow = {name: sum(value for _, target, value, _ in links if target == name) for name in names}
    outflow = {name: sum(value for source, _, value, _ in links if source == name) for name in names}
    totals = {name: max(inflow[name], outflow[name]) for name in names}
    figure = go.Figure(
        go.Sankey(
            arrangement="snap",
            valueformat=",.0f",
            valuesuffix=" kW",
            node={
                "label": [f"{name}: {totals[name]:,.0f} kW" for name in names],
                "customdata": [SANKEY_DESCRIPTIONS[name] for name in names],
                "hovertemplate": "<b>%{label}</b><br>%{customdata}<extra></extra>",
                "color": [ENERGY_COLORS[kind[name]] for name in names],
                "pad": 18,
                "thickness": 14,
                "line": {"color": theme.SURFACE, "width": 2},
            },
            link={
                "source": [names.index(source) for source, _, _, _ in links],
                "target": [names.index(target) for _, target, _, _ in links],
                "value": [value for _, _, value, _ in links],
                "color": [_with_alpha(ENERGY_COLORS[color], 0.35) for _, _, _, color in links],
            },
            textfont={"color": theme.INK_PRIMARY, "size": 12, "family": theme.FONT_FAMILY},
        )
    )
    figure.update_layout(
        theme.plotly_layout(
            height=SANKEY_HEIGHT,
            title={"text": "Energy flow [kW]", "font": {"color": theme.INK_PRIMARY, "size": 15}},
            margin={"l": 10, "r": 10, "t": 45, "b": 10},
        )
    )
    return figure


def _with_alpha(color, alpha):
    """Return an rgba() string for a "#rrggbb" color."""
    red, green, blue = (int(color[index : index + 2], 16) for index in (1, 3, 5))
    return f"rgba({red}, {green}, {blue}, {alpha})"


# --- Time history (SPEC 8.4) -------------------------------------------------------------------------

TIME_HISTORY_HEIGHT = 520  # px


def time_history_figure(history, schedule):
    """Return thrust, T4, fuel flow and air flow against time for a throttle run.

    Inputs:
        history: thermo.dynamics.TimeHistory.
        schedule: ((start time [s], throttle fraction [-]), ...); changes are marked
            with vertical lines.
    Output:
        go.Figure with four panels sharing the time axis.
    """
    figure = make_subplots(
        rows=2,
        cols=2,
        shared_xaxes=True,
        vertical_spacing=0.14,
        horizontal_spacing=0.09,
        subplot_titles=("Thrust [kN]", "Turbine inlet temperature T4 [K]", "Fuel flow [kg/s]", "Air flow [kg/s]"),
    )
    hover = "t = %{x:.2f} s<br>%{y:.4g}<extra></extra>"
    line = {"color": theme.SERIES[0], "width": 2}
    panels = (
        (history.thrust / N_PER_KN, 1, 1),
        (history.m_dot_f, 2, 1),
        (history.m_dot_a, 2, 2),
    )
    for values, row, col in panels:
        figure.add_trace(
            go.Scatter(x=history.t, y=values, line=line, hovertemplate=hover, showlegend=False), row=row, col=col
        )
    figure.add_trace(
        go.Scatter(
            x=history.t,
            y=history.T4_cmd,
            name="commanded T4",
            line={"color": theme.INK_MUTED, "width": 1.5, "dash": "dash", "shape": "hv"},
            hovertemplate=hover,
        ),
        row=1,
        col=2,
    )
    figure.add_trace(
        go.Scatter(x=history.t, y=history.T4, name="T4 (lags the command)", line=line, hovertemplate=hover),
        row=1,
        col=2,
    )
    for start, _ in schedule[1:]:
        figure.add_vline(x=start, line={"color": theme.AXIS, "width": 1})
    figure.update_layout(
        theme.plotly_layout(
            height=TIME_HISTORY_HEIGHT,
            hovermode="x unified",
            legend={"orientation": "h", "x": 0.5, "xanchor": "right", "y": 1.13, "font": {"color": theme.INK_SECONDARY}},
            margin={"l": 60, "r": 20, "t": 70, "b": 50},
        )
    )
    axis_style = {"gridcolor": theme.GRID, "linecolor": theme.AXIS, "zeroline": False,
                  "tickfont": {"color": theme.INK_SECONDARY}}
    figure.update_xaxes(**axis_style)
    figure.update_yaxes(**axis_style)
    figure.update_xaxes(title_text="Time [s]", row=2)
    figure.update_annotations(font={"color": theme.INK_PRIMARY, "size": 13})
    return figure


def what_if_figure(curve, field, current, chosen):
    """Return thrust and TSFC against one input across its range (the Engineer part pages, SPEC 15.3).

    Inputs:
        curve: ui.part_demos.what_if_curve() lists {"value", "thrust", "tsfc"}.
        field: the input's name (axis title).
        current: the engine's value (dotted line); chosen: the slider's value (solid line).
    Output:
        go.Figure with thrust on the left axis and TSFC on the right.
    """
    tsfc = [value if value is not None else float("nan") for value in curve["tsfc"]]
    figure = go.Figure([
        go.Scatter(x=curve["value"], y=curve["thrust"], name="Thrust [kN]", mode="lines+markers",
                   line={"color": theme.SERIES[0], "width": 2}, marker={"size": 5}),
        go.Scatter(x=curve["value"], y=tsfc, name="TSFC [g/(kN s)]", mode="lines+markers", yaxis="y2",
                   line={"color": theme.SERIES[1], "width": 2}, marker={"size": 5}),
    ])
    figure.add_vline(x=current, line={"color": theme.INK_MUTED, "dash": "dot", "width": 1.5})
    figure.add_vline(x=chosen, line={"color": theme.INK_PRIMARY, "width": 1.5})
    figure.update_layout(
        theme.plotly_layout(
            height=WHAT_IF_HEIGHT,
            legend={"orientation": "h", "y": -0.25, "font": {"color": theme.INK_SECONDARY}},
            yaxis2={"overlaying": "y", "side": "right", "title": {"text": "TSFC [g/(kN s)]"},
                    "gridcolor": theme.GRID, "color": theme.INK_SECONDARY},
            hovermode="x unified",
        )
    )
    figure.update_xaxes(title_text=f"{field} (dotted: this engine, solid: what-if)")
    figure.update_yaxes(title_text="Thrust [kN]", selector={"overlaying": None})
    return figure


COMBUSTOR_PROFILE_HEIGHT = 360  # px
ZONE_SHADE_ALPHA = 0.07  # -, opacity of the zone bands


def combustor_profile_figure(state, zones):
    """Return the temperature and pressure along the combustor (the Combustor Lab, SPEC 16.2.2).

    Inputs:
        state: analysis.combustor_lab.LabState.
        zones: ((label, x_start, x_end), ...) bands to shade, positions along the liner (0 to 1).
    Output:
        go.Figure: gas temperature [K] on the left axis; the pressure outside the liner (P3)
        and inside it (P4) [kPa] on the right axis.
    """
    x = [100.0 * value for value in state.x]
    figure = go.Figure([
        go.Scatter(x=x, y=list(state.T_profile), name="Gas temperature [K] (zone average)", mode="lines",
                   line={"color": theme.SERIES[1], "width": 2.5},
                   hovertemplate="%{x:.0f} % along the liner<br>T = %{y:.0f} K<extra></extra>"),
        go.Scatter(x=[x[0], x[-1]], y=[state.P3, state.P3], name="Pressure outside the liner, P3 [kPa]",
                   mode="lines", yaxis="y2", line={"color": theme.SERIES[0], "width": 1.5, "dash": "dash"},
                   hovertemplate="P3 = %{y:.0f} kPa<extra></extra>"),
        go.Scatter(x=[x[0], x[-1]], y=[state.P4, state.P4], name="Pressure inside the liner, P4 [kPa]",
                   mode="lines", yaxis="y2", line={"color": theme.SERIES[0], "width": 2},
                   hovertemplate="P4 = %{y:.0f} kPa<extra></extra>"),
    ])
    for label, start, end in zones:
        figure.add_vrect(x0=100.0 * start, x1=100.0 * end, fillcolor=_with_alpha(theme.INK_SECONDARY, ZONE_SHADE_ALPHA),
                         line_width=0, annotation_text=label, annotation_position="top left",
                         annotation_font={"color": theme.INK_SECONDARY, "size": 11})
    span = max(state.P3 - state.P4, 0.02 * state.P3)
    figure.update_layout(
        theme.plotly_layout(
            height=COMBUSTOR_PROFILE_HEIGHT,
            legend={"orientation": "h", "y": -0.28, "font": {"color": theme.INK_SECONDARY}},
            yaxis2={"overlaying": "y", "side": "right", "title": {"text": "P [kPa]"}, "gridcolor": theme.GRID,
                    "color": theme.INK_SECONDARY, "range": [state.P4 - 2.0 * span, state.P3 + 2.0 * span]},
            hovermode="x unified",
        )
    )
    figure.update_xaxes(title_text="Position along the liner [%] (0 = dome, 100 = exit to the turbine)",
                        range=[0, 100])
    figure.update_yaxes(title_text="T [K]", selector={"overlaying": None})
    return figure
