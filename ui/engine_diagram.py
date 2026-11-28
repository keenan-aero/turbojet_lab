"""Animated engine cross-section with gauges and spool-up playback (SPEC 8.2 and Rev 3).

Python prepares the data; the browser does all the animation. For each spool-up
transient this module integrates the lag equation once with solve_ivp
(thermo.dynamics.simulate_rk45), evaluates the steady cycle at every sample
(quasi-steady assumption), and sends the arrays to the component in
ui/engine_diagram.js. The script plays them back in real time and draws the engine,
flow particles, combustor glow, exhaust plume and the five gauges, so the gauges
follow the playback without any Streamlit reruns.

The payload builders are pure functions; render() is the only Streamlit call.
"""

import json
import math
from dataclasses import replace
from pathlib import Path

import streamlit as st

from thermo import run_cycle
from thermo.constants import INPUT_RANGES
from thermo.dynamics import commanded_T4, quasi_steady_inputs, simulate_rk45, spool_fraction
from thermo.engine import STATION_IDS
from ui import spool, theme
from ui.operating import ambient_state

SCRIPT = (Path(__file__).resolve().parent / "engine_diagram.js").read_text(encoding="utf-8")
COMPONENT_HEIGHT = 580  # px, fixed height for Streamlit versions without st.iframe (drawing at full scale)
SIGNIFICANT_DIGITS = 6  # rounding of payload numbers, to keep the page small
N_PER_KN = 1000.0  # N/kN

# Gauge ranges, scaled with the design air flow so a larger engine still fits.
THRUST_RANGE_PER_KG_S = 1.4  # kN per kg/s of design air flow
FUEL_RANGE_PER_KG_S = 0.05  # kg/s of fuel per kg/s of design air flow
PRESSURE_RATIO_RANGE = (0, 40)  # -
TSFC_RANGE = (0, 60)  # g/(kN*s)
T4_GAUGE_HEADROOM = 150.0  # K above the blade limit
CAUTION_BAND = 50.0  # K below the blade limit (SPEC 7)
GLOW_REFERENCE_T4 = INPUT_RANGES["T4"][1]  # K, full glow at the fuel flow for the highest allowed T4

_TEMPLATE = """<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body><div id="root"></div>
<script>window.ENGINE_PAYLOAD = __PAYLOAD__;</script>
<script>__SCRIPT__</script>
</body></html>"""


def nice_ceiling(value):
    """Round up to 1, 2 or 5 times a power of ten (a clean gauge end value)."""
    if value <= 0:
        return 1.0
    power = 10.0 ** math.floor(math.log10(value))
    for step in (1.0, 2.0, 5.0, 10.0):
        if value <= step * power:
            return step * power
    return 10.0 * power


def _clean(value):
    """Return a JSON-safe number: rounded, with NaN and infinities as None."""
    if value is None:
        return None
    value = float(value)
    if not math.isfinite(value):
        return None
    return float(f"{value:.{SIGNIFICANT_DIGITS}g}")


def glow_reference(design):
    """Return the fuel flow that gives full combustor glow [kg/s] for this design.

    Input:
        design: EngineInputs at the design settings.
    Output:
        Fuel flow at full spool and the highest allowed T4, or None if not computable.
    """
    fuel = run_cycle(replace(design, T4=GLOW_REFERENCE_T4)).m_dot_f
    return fuel if math.isfinite(fuel) and fuel > 0.0 else None


def cycle_samples(design, times, throttles, T4_values):
    """Evaluate the quasi-steady cycle at each playback sample.

    Inputs:
        design: EngineInputs at the design settings (design.T4 = maximum T4).
        times: sample times [s].
        throttles: throttle fractions [-] at each sample.
        T4_values: turbine inlet temperatures [K] at each sample.
    Output:
        Columnar dict of JSON-safe lists: t [s], throttle [-], T4_cmd [K], spool [-],
        m_dot_a, m_dot_e, m_dot_f [kg/s], thrust [kN], tsfc [g/(kN*s)], glow [0-1],
        valid, and per station T [K], P [kPa], V [m/s], v [m^3/kg].
    Equations:
        Each sample is run_cycle at quasi_steady_inputs(design, T4) (SPEC 5);
        glow = m_dot_f/m_dot_f(T4 = 2000 K, full spool), clipped to [0, 1].
    """
    reference = glow_reference(design)
    columns = {name: [] for name in ("t", "throttle", "T4_cmd", "spool", "m_dot_a", "m_dot_e", "m_dot_f", "thrust",
                                     "tsfc", "glow", "valid")}
    stations = {key: {"T": [], "P": [], "V": [], "v": []} for key in STATION_IDS}
    for t, throttle, T4 in zip(times, throttles, T4_values):
        result = run_cycle(quasi_steady_inputs(design, T4))
        performance = result.performance
        glow = min(max(result.m_dot_f / reference, 0.0), 1.0) if reference and math.isfinite(result.m_dot_f) else 0.0
        columns["t"].append(_clean(t))
        columns["throttle"].append(_clean(throttle))
        columns["T4_cmd"].append(_clean(commanded_T4(throttle, design.T4)))
        columns["spool"].append(_clean(spool_fraction(T4, design.T4)))
        columns["m_dot_a"].append(_clean(result.m_dot_a))
        columns["m_dot_e"].append(_clean(result.m_dot_out))
        columns["m_dot_f"].append(_clean(result.m_dot_f))
        columns["thrust"].append(_clean(performance.thrust / N_PER_KN))
        columns["tsfc"].append(_clean(performance.tsfc_g_per_kN_s))
        columns["glow"].append(_clean(glow))
        columns["valid"].append(bool(result.valid))
        for key in STATION_IDS:
            station = result.stations[key]
            for name in ("T", "P", "V", "v"):
                stations[key][name].append(_clean(getattr(station, name)))
    columns["stations"] = stations
    return columns


def playback_samples(design, transient):
    """Integrate one spool-up transient with solve_ivp and sample the cycle along it.

    Inputs:
        design: EngineInputs at the design settings.
        transient: ui.spool.Transient.
    Output:
        cycle_samples() dict. The last sample is placed exactly on the steady point of
        the final command, so the gauges end on the same numbers as the tables.
    Equation:
        dT4/dt = (T4_cmd - T4)/tau, RK45.
    """
    history = simulate_rk45(
        design,
        transient.schedule,
        transient.t_end,
        tau=transient.tau,
        n_output=spool.sample_count(transient),
        T4_initial=transient.T4_initial,
    )
    T4_values = list(history.T4)
    T4_values[-1] = commanded_T4(transient.final_throttle, design.T4)
    return cycle_samples(design, history.t, history.throttle, T4_values)


def steady_samples(design, throttle_fraction):
    """Return a single sample at the steady point for a throttle setting."""
    return cycle_samples(design, [0.0], [throttle_fraction], [commanded_T4(throttle_fraction, design.T4)])


def gauge_specs(design):
    """Return the five gauge definitions: thrust, T4, fuel flow, pressure ratio, TSFC.

    Input:
        design: EngineInputs (for the ranges and the blade limit).
    Output:
        List of dicts with title, range, digits, color, and for T4 the caution and red
        bands, the limit marker and heat-scale coloring.
    """
    limit = design.T_blade_limit
    T4_range = [theme.TEMPERATURE_MIN, max(limit + T4_GAUGE_HEADROOM, theme.TEMPERATURE_MAX)]
    return [
        {"title": "Thrust [kN]", "range": [0, nice_ceiling(THRUST_RANGE_PER_KG_S * design.m_dot_a)], "digits": 1,
         "color": theme.SERIES[0]},
        {
            "title": "T4 [K]",
            "range": T4_range,
            "digits": 0,
            "heat": True,
            "color": theme.SERIES[0],
            "threshold": limit,
            "bands": [
                {"from": limit - CAUTION_BAND, "to": limit, "color": "rgba(250, 178, 25, 0.45)"},
                {"from": limit, "to": T4_range[1], "color": "rgba(208, 59, 59, 0.55)"},
            ],
        },
        {"title": "Fuel flow [kg/s]", "range": [0, nice_ceiling(FUEL_RANGE_PER_KG_S * design.m_dot_a)], "digits": 3,
         "color": theme.SERIES[0]},
        {"title": "Pressure ratio", "range": list(PRESSURE_RATIO_RANGE), "digits": 1, "color": theme.SERIES[0]},
        {"title": "TSFC [g/(kN s)]", "range": list(TSFC_RANGE), "digits": 2, "color": theme.SERIES[0]},
    ]


def theme_colors():
    """Return the theme tokens the component draws with."""
    return {
        "page": theme.PAGE,
        "surface": theme.SURFACE,
        "surface_raised": theme.SURFACE_RAISED,
        "ink_primary": theme.INK_PRIMARY,
        "ink_secondary": theme.INK_SECONDARY,
        "ink_muted": theme.INK_MUTED,
        "grid": theme.GRID,
        "axis": theme.AXIS,
        "good": theme.STATUS_GOOD,
        "warning": theme.STATUS_WARNING,
        "critical": theme.STATUS_CRITICAL,
        "font": theme.FONT_FAMILY,
    }


def build_payload(design, running, samples=None, transient=None, now=0.0):
    """Assemble everything the component needs.

    Inputs:
        design: EngineInputs at the design settings.
        running: whether the engine is started.
        samples: cycle_samples() dict to play (None when stopped).
        transient: ui.spool.Transient being played, or None for a steady display.
        now: wall-clock time [s], used to find how far the playback has got.
    Output:
        JSON-serializable dict.
    """
    T0, P0 = ambient_state(design)
    playing = running and transient is not None and samples is not None and len(samples["t"]) > 1
    return {
        "running": bool(running),
        "paused": bool(playing and transient.paused_at is not None),
        "t_offset": spool.elapsed(transient, now) if playing else 0.0,
        "t_end": transient.t_end if playing else 0.0,
        "samples": samples if running else None,
        "ambient": {"T0": _clean(T0), "P0": _clean(P0)},
        "design": {"r_p": design.r_p, "m_dot_design": design.m_dot_a},
        "gauges": gauge_specs(design),
        "heat_scale": [[T, color] for T, color in theme.TEMPERATURE_STOPS],
        "colors": theme_colors(),
    }


def page_html(payload):
    """Return the component page: the payload as a script variable, then the drawing script."""
    data = json.dumps(payload, allow_nan=False, separators=(",", ":")).replace("</", "<\\/")
    return _TEMPLATE.replace("__PAYLOAD__", data).replace("__SCRIPT__", SCRIPT)


def render(payload):
    """Draw the component (the only Streamlit call in this module).

    Newer Streamlit embeds HTML with st.iframe and deprecates components.v1.html;
    older versions, back to the 1.44 minimum, only have components.v1.html. The page
    is generated entirely by this module, never from user-supplied HTML.
    """
    html = page_html(payload)
    if hasattr(st, "iframe"):
        st.iframe(html, height="content")  # sizes itself to the drawing, which scales with the page width
    else:
        import streamlit.components.v1 as components  # Streamlit before st.iframe existed

        components.html(html, height=COMPONENT_HEIGHT)
