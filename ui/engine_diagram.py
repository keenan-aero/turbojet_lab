"""Animated engine cross-section, gauges, live charts and spool-up playback (SPEC 8.2, Rev 3, 14.6).

Python prepares the data; the browser does all the animation. For each spool-up
transient this module integrates the lag equation once with solve_ivp
(thermo.dynamics.simulate_rk45), evaluates the steady cycle at every sample
(quasi-steady assumption), and sends the arrays to the component. Its scripts
(ui/component_common.js, ui/live_charts.js and ui/engine_diagram.js, joined into one
page) play them back in real time and draw the engine, flow particles, combustor
glow, exhaust plume, gauges and the live charts (T-s, P-v, temperature and pressure
through the engine, energy split, data recorder, performance maps). Gauges and
charts follow the playback without any Streamlit reruns.

What each level sees (SPEC 14.2) is set here: gauge units through linear
conversions (ui/units.py), the names of the parts, and which chart panels appear.

The component is two-way (ui/tc_component.py, SPEC 15.2): the parts of the engine
are interactive (hover readings, click to focus, "Explore" to open the part's page),
and clicks reach Python without reloading the page. interaction() describes the
parts for the level; ui/parts.py handles the events.

The payload builders are pure functions; render() is the only Streamlit call.
"""

import math
from dataclasses import replace

import numpy as np

from thermo import run_cycle
from thermo.constants import INPUT_RANGES, T4_IDLE
from thermo.dynamics import commanded_T4, quasi_steady_inputs, simulate_rk45, spool_fraction
from thermo.engine import COMPONENT_NAMES, IDEAL_POINT_IDS, STATION_IDS
from ui import content, parts, spool, tc_component, theme, tokens, units
from ui.operating import ambient_state
from ui.plots import energy_flows

SCRIPT_DIR = tc_component.FRONTEND  # ui/frontend/, served by the component
SCRIPT_FILES = ("component_common.js", "live_charts.js", "engine_diagram.js")  # loaded in this order
SCRIPT = "\n".join((SCRIPT_DIR / name).read_text(encoding="utf-8") for name in SCRIPT_FILES)
MODES = ("full", "map", "follow")  # full engine view; compact map on the part page; Follow the Air taps
SIGNIFICANT_DIGITS = 6  # rounding of payload numbers, to keep the page small
N_PER_KN = 1000.0  # N/kN
DEGREE = "\u00b0"  # degree sign (escape keeps the source ASCII)

# Gauge ranges, scaled with the design air flow so a larger engine still fits.
THRUST_RANGE_PER_KG_S = 1.4  # kN per kg/s of design air flow
FUEL_RANGE_PER_KG_S = 0.05  # kg/s of fuel per kg/s of design air flow
PRESSURE_RATIO_RANGE = (0, 40)  # -
TSFC_RANGE = (0, 60)  # g/(kN*s)
T4_GAUGE_HEADROOM = 150.0  # K above the blade limit
CAUTION_BAND = 50.0  # K below the blade limit (SPEC 7)
GLOW_REFERENCE_T4 = INPUT_RANGES["T4"][1]  # K, full glow at the fuel flow for the highest allowed T4
RECORDER_T4_FLOOR = T4_IDLE - 100.0  # K, bottom of the recorder's T4 lane
AIR_FLOW_HEADROOM = 1.05  # -, top of the recorder's air-flow lane per design air flow
TWEEN_SECONDS = 0.6  # s, animation from the old to the new state after a setting changes
TEMPERATURE_ROUNDING = 100.0  # K or deg C, gauge and recorder temperature ranges end on multiples of this

# Playback data for the live charts: process paths are sent at keyframes, not every sample.
MAX_KEYFRAMES = 60  # -, cap on keyframes per playback
PATH_POINTS_SENT = 13  # -, points per process path sent to the browser (of thermo PATH_POINTS)
ENERGY_FIELDS = ("fuel", "combustion_loss", "compressor_work", "turbine_work", "shaft_loss", "jet_kinetic",
                 "exhaust_heat")
STATION_FIELDS = ("T", "P", "V", "v", "s")
IDEAL_FIELDS = ("T", "P", "s", "v")

PANEL_TITLES = {
    "numbers": "Live performance",
    "ts": "T-s diagram (live)",
    "pv": "P-v diagram, log scales (live)",
    "along": "Temperature and pressure through the engine",
    "energy": "Where the fuel energy goes",
    "recorder": "Data recorder: last 30 s",
    "map_thrust": "Specific thrust map: you are here",
    "map_tsfc": "TSFC map: you are here",
    "operating_line": "Operating line: thrust and TSFC against throttle",
    "part": "Before and after this part",
}
LEVEL_PANELS = {
    "engineer": ("numbers", "ts", "pv", "along", "energy", "recorder", "map_thrust", "map_tsfc", "operating_line"),
    "pilot": ("along", "energy", "recorder"),
    "explorer": (),
}
MAP_PANELS = ("map_thrust", "map_tsfc", "operating_line")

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


def throttle_equivalent(T4, T4_max, T4_idle=T4_IDLE):
    """Return the throttle setting [-] whose steady T4 equals T4 (where a marker sits on the operating line).

    Equation: inverse of T4 = T4_idle + throttle*(T4_max - T4_idle), clipped to [0, 1].
    """
    if T4_max <= T4_idle:
        return 1.0
    return min(max((T4 - T4_idle) / (T4_max - T4_idle), 0.0), 1.0)


def keyframe_indices(count):
    """Return the sample indices at which process paths are sent: evenly spaced, with the last sample."""
    stride = max(1, math.ceil(count / MAX_KEYFRAMES))
    indices = list(range(0, count, stride))
    if indices[-1] != count - 1:
        indices.append(count - 1)
    return indices


def path_point_indices(length, points=PATH_POINTS_SENT):
    """Return which points of a process path are sent (evenly spaced, both ends kept)."""
    if length == 0:
        return []
    return sorted(set(int(index) for index in np.round(np.linspace(0, length - 1, min(points, length)))))


def _evaluate(design, times, throttles, T4_values):
    """Run the quasi-steady cycle at each sample; return (samples, cycle). See live_samples()."""
    reference = glow_reference(design)
    names = ("t", "throttle", "T4_cmd", "spool", "m_dot_a", "m_dot_e", "m_dot_f", "thrust", "tsfc", "glow", "valid",
             "specific_thrust", "eta_th", "eta_p", "eta_o", "heat_input", "throttle_equiv")
    columns = {name: [] for name in names + tuple(f"energy_{field}" for field in ENERGY_FIELDS)}
    stations = {key: {name: [] for name in STATION_FIELDS} for key in STATION_IDS}
    count = len(times)
    keyframes = keyframe_indices(count) if count else []
    keyframe_set = set(keyframes)
    paths = {name: {field: [] for field in IDEAL_FIELDS} for name in COMPONENT_NAMES}
    ideal = {key: {field: [] for field in IDEAL_FIELDS} for key in IDEAL_POINT_IDS}
    for index, (t, throttle, T4) in enumerate(zip(times, throttles, T4_values)):
        result = run_cycle(quasi_steady_inputs(design, T4))
        performance = result.performance
        glow = min(max(result.m_dot_f / reference, 0.0), 1.0) if reference and math.isfinite(result.m_dot_f) else 0.0
        row = {
            "t": t, "throttle": throttle, "T4_cmd": commanded_T4(throttle, design.T4),
            "spool": spool_fraction(T4, design.T4), "m_dot_a": result.m_dot_a, "m_dot_e": result.m_dot_out,
            "m_dot_f": result.m_dot_f, "thrust": performance.thrust / N_PER_KN, "tsfc": performance.tsfc_g_per_kN_s,
            "glow": glow, "specific_thrust": performance.specific_thrust, "eta_th": performance.eta_th,
            "eta_p": performance.eta_p, "eta_o": performance.eta_o, "heat_input": performance.heat_input_rate,
            "throttle_equiv": throttle_equivalent(T4, design.T4),
        }
        for name, value in row.items():
            columns[name].append(_clean(value))
        columns["valid"].append(bool(result.valid))
        flows = energy_flows(result)
        for field in ENERGY_FIELDS:
            columns[f"energy_{field}"].append(_clean(flows[field]))
        for key in STATION_IDS:
            station = result.stations[key]
            for name in STATION_FIELDS:
                stations[key][name].append(_clean(getattr(station, name)))
        if index in keyframe_set:
            for name in COMPONENT_NAMES:
                path = result.paths[name]
                picked = path_point_indices(len(path.T))
                for field in IDEAL_FIELDS:
                    values = getattr(path, field)
                    paths[name][field].append([_clean(values[i]) for i in picked])
            for key in IDEAL_POINT_IDS:
                point = result.ideal_points[key]
                for field in IDEAL_FIELDS:
                    ideal[key][field].append(_clean(getattr(point, field)))
    columns["stations"] = stations
    cycle = {"index": keyframes, "paths": paths, "ideal": ideal}
    return columns, cycle


def live_samples(design, times, throttles, T4_values):
    """Evaluate the quasi-steady cycle at each playback sample, for the gauges and the live charts.

    Inputs:
        design: EngineInputs at the design settings (design.T4 = maximum T4).
        times: sample times [s].
        throttles: throttle fractions [-] at each sample.
        T4_values: turbine inlet temperatures [K] at each sample.
    Output:
        (samples, cycle).
        samples: columnar dict of JSON-safe lists: t [s], throttle [-], T4_cmd [K],
            spool [-], m_dot_a, m_dot_e, m_dot_f [kg/s], thrust [kN], tsfc [g/(kN*s)],
            glow [0-1], valid, specific_thrust [N*s/kg], eta_th, eta_p, eta_o [-],
            heat_input [kW], throttle_equiv [-], energy_<flow> [kW] for each energy
            flow of ui.plots.energy_flows, and per station T [K], P [kPa], V [m/s],
            v [m^3/kg], s [kJ/(kg*K)].
        cycle: the process paths and ideal points at keyframe samples (index = which
            samples): paths[component][T|P|s|v] and ideal[3s|5s|6s][T|P|s|v], one entry
            per keyframe, with PATH_POINTS_SENT points per path.
    Equations:
        Each sample is run_cycle at quasi_steady_inputs(design, T4) (SPEC 5);
        glow = m_dot_f/m_dot_f(T4 = 2000 K, full spool), clipped to [0, 1].
    """
    return _evaluate(design, times, throttles, T4_values)


def cycle_samples(design, times, throttles, T4_values):
    """Return only the samples of live_samples() (the gauges' data)."""
    return _evaluate(design, times, throttles, T4_values)[0]


def _playback_inputs(design, transient):
    """Integrate one transient with solve_ivp and return (times, throttles, T4 values).

    The last T4 is placed exactly on the steady point of the final command, so the
    gauges end on the same numbers as the tables.
    Equation: dT4/dt = (T4_cmd - T4)/tau, RK45.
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
    return history.t, history.throttle, T4_values


def playback_samples(design, transient):
    """Integrate one spool-up transient with solve_ivp and sample the cycle along it (gauge data only)."""
    return cycle_samples(design, *_playback_inputs(design, transient))


def live_playback(design, transient):
    """Return (samples, cycle) for a spool-up transient (see live_samples)."""
    return live_samples(design, *_playback_inputs(design, transient))


def steady_samples(design, throttle_fraction):
    """Return a single sample at the steady point for a throttle setting."""
    return cycle_samples(design, [0.0], [throttle_fraction], [commanded_T4(throttle_fraction, design.T4)])


def live_steady(design, throttle_fraction):
    """Return (samples, cycle) for the steady point at a throttle setting."""
    return live_samples(design, [0.0], [throttle_fraction], [commanded_T4(throttle_fraction, design.T4)])


def state_at(design, transient, t):
    """Return (samples, cycle) with one sample: the state of a transient at playback time t.

    Used to animate from the old state when a setting changes (SPEC 14.6 item 4).
    Equation: T4 from the exact lag solution (spool.T4_at), then run_cycle.
    """
    T4 = spool.T4_at(transient, t)
    return live_samples(design, [0.0], [transient.final_throttle], [T4])


# --- Gauges ---------------------------------------------------------------------------------------


def _gauge(title, source, value_range, digits, conversion="none", fuel_price=None, **extra):
    """Return one gauge definition with its linear unit conversion."""
    spec = {"title": title, "source": source, "range": value_range, "digits": digits, "color": theme.SERIES[0]}
    spec.update(units.linear_spec(conversion, fuel_price))
    spec.update(extra)
    return spec


def round_range(low, high, step=TEMPERATURE_ROUNDING):
    """Return [low, high] widened to whole multiples of step (clean end labels in deg C)."""
    return [float(math.floor(low / step) * step), float(math.ceil(high / step) * step)]


def _T4_gauge(design, title, conversion):
    """Return the T4 gauge, with the caution and red bands and the blade-limit marker, in shown units."""
    limit = design.T_blade_limit
    to_shown = units.linear_spec(conversion)
    raw_range = [theme.TEMPERATURE_MIN, max(limit + T4_GAUGE_HEADROOM, theme.TEMPERATURE_MAX)]

    def shown(T):
        return _clean(units.apply(to_shown, T))

    shown_range = [shown(T) for T in raw_range]
    if conversion != "none":
        shown_range = round_range(*shown_range)
    return _gauge(
        title, "T4", shown_range, 0, conversion,
        heat=True,
        threshold=shown(limit),
        bands=[
            {"from": shown(limit - CAUTION_BAND), "to": shown(limit), "color": "rgba(250, 178, 25, 0.45)"},
            {"from": shown(limit), "to": shown(raw_range[1]), "color": "rgba(208, 59, 59, 0.55)"},
        ],
    )


def gauge_specs(design, level="engineer", fuel_price=None):
    """Return the gauge definitions for a level.

    Inputs:
        design: EngineInputs (for the ranges and the blade limit).
        level: "engineer" (thrust, T4, fuel flow, pressure ratio, TSFC), "pilot"
            (thrust kN, T4 deg C, fuel L/h, fuel cost US$/h, CO2 kg/h) or "explorer"
            (push in cars, fire heat deg C, fuel in buckets per minute).
        fuel_price: US$/US gal for the Pilot cost gauge (default: the sourced price).
    Output:
        List of dicts: title, source (sample quantity), scale and offset (shown =
        raw*scale + offset), range and bands in shown units, digits, color, and for
        T4 the heat-scale coloring (from the raw kelvin value).
    """
    thrust_max = nice_ceiling(THRUST_RANGE_PER_KG_S * design.m_dot_a)  # kN
    fuel_max = FUEL_RANGE_PER_KG_S * design.m_dot_a  # kg/s
    if level == "explorer":
        words = content.sections("comparisons", "explorer")
        cars = units.linear_spec("cars")["scale"]
        buckets = units.linear_spec("buckets")["scale"]
        return [
            _gauge(words["gauge.push"], "thrust", [0, nice_ceiling(thrust_max * cars)], 1, "cars"),
            _T4_gauge(design, words["gauge.temperature"], "celsius"),
            _gauge(words["gauge.fuel"], "m_dot_f", [0, nice_ceiling(fuel_max * buckets)], 1, "buckets"),
        ]
    if level == "pilot":
        price = units.default_fuel_price() if fuel_price is None else fuel_price
        liters = units.linear_spec("L_per_h")["scale"]
        dollars = units.linear_spec("usd_per_h", price)["scale"]
        co2 = units.linear_spec("co2_per_h")["scale"]
        return [
            _gauge("Thrust [kN]", "thrust", [0, thrust_max], 1),
            _T4_gauge(design, f"T4 [{DEGREE}C]", "celsius"),
            _gauge("Fuel [L/h]", "m_dot_f", [0, nice_ceiling(fuel_max * liters)], 0, "L_per_h"),
            _gauge("Fuel cost [US$/h]", "m_dot_f", [0, nice_ceiling(fuel_max * dollars)], 0, "usd_per_h", price),
            _gauge("CO\u2082 [kg/h]", "m_dot_f", [0, nice_ceiling(fuel_max * co2)], 0, "co2_per_h"),
        ]
    return [
        _gauge("Thrust [kN]", "thrust", [0, thrust_max], 1),
        _T4_gauge(design, "T4 [K]", "none"),
        _gauge("Fuel flow [kg/s]", "m_dot_f", [0, nice_ceiling(fuel_max)], 3),
        _gauge("Pressure ratio", "r_p", list(PRESSURE_RATIO_RANGE), 1),
        _gauge("TSFC [g/(kN s)]", "tsfc", list(TSFC_RANGE), 2),
    ]


# --- Level vocabulary, panels and recorder lanes ------------------------------------------------------


def vocabulary(level):
    """Return the words the component draws for a level.

    Output:
        dict: sections {label: {name, real}}, stations {id: {name, definition}},
        show_badges, temperature ("K", "C_K" or "C_F"), and for Explorer the thrust
        comparisons (push: objects with their count per kN of thrust, from sourced
        masses) and temperature comparisons (heat: ranges in K, hottest first).
    """
    words = {
        "sections": units.section_labels(level),
        "stations": units.station_vocabulary(level),
        "show_badges": level != "explorer",
        "temperature": {"explorer": "C_F", "pilot": "C_K"}.get(level, "K"),
        "legend_note": (content.section("comparisons", "legend_note", "explorer") if level == "explorer"
                        else "same scale as the T-s chart; particle and blade speeds are illustrative"),
        "push": None,
        "heat": None,
    }
    if level == "explorer":
        phrases = content.sections("comparisons", "explorer")
        words["push"] = {
            "objects": [
                {"key": key, "per_kN": N_PER_KN / units.weight_N(key), "plural": phrases[f"plural.{key}"],
                 "single": phrases.get(f"single.{key}", "")}
                for key in units.COMPARISON_MASSES
            ],
            "template": phrases["push"],
            "weak": phrases["push.weak"],
        }
        references = sorted(units.TEMPERATURE_REFERENCES, key=lambda key: -units.reference_range_K(key)[1])
        words["heat"] = [
            {
                "low": units.reference_range_K(key)[0],
                "high": units.reference_range_K(key)[1],
                "hotter": content.fill(phrases["hotter"], {"thing": phrases[f"thing.{key}"]}),
                "about": content.fill(phrases["about"], {"thing": phrases[f"thing.{key}"]}),
            }
            for key in references
        ]
    return words


def panel_list(level, hide=(), show=()):
    """Return the chart panels for a level as [{id, title}], minus `hide`, plus `show`."""
    ids = [panel for panel in LEVEL_PANELS.get(level, LEVEL_PANELS["engineer"]) if panel not in hide]
    ids += [panel for panel in show if panel not in ids]
    order = list(PANEL_TITLES)
    return [{"id": panel, "title": PANEL_TITLES[panel]} for panel in sorted(ids, key=order.index)]


def chart_units(level):
    """Return the temperature unit the charts use: K, or deg C for Pilot."""
    if level == "pilot":
        return {"T": {**units.linear_spec("celsius"), "label": f"{DEGREE}C"}}
    return {"T": {**units.linear_spec("none"), "label": "K"}}


def recorder_lanes(design, level="engineer"):
    """Return the strip-chart lanes: thrust, T4 (with the command), fuel flow and air flow.

    Output:
        List of dicts: source, title, range (shown units), scale, offset, digits, and
        command (draw the commanded T4 as a dashed line).
    """
    T4_top = max(design.T_blade_limit + T4_GAUGE_HEADROOM, design.T4 + T4_GAUGE_HEADROOM)
    temperature = "celsius" if level == "pilot" else "none"
    temperature_spec = units.linear_spec(temperature)
    fuel_max = nice_ceiling(FUEL_RANGE_PER_KG_S * design.m_dot_a)
    lanes = [
        {"source": "thrust", "title": "Thrust [kN]", "range": [0, nice_ceiling(THRUST_RANGE_PER_KG_S * design.m_dot_a)],
         "digits": 1, **units.linear_spec("none")},
        {"source": "T4", "title": f"T4 [{chart_units(level)['T']['label']}] (dashed: command)",
         "range": round_range(units.apply(temperature_spec, RECORDER_T4_FLOOR), units.apply(temperature_spec, T4_top)),
         "digits": 0, "command": True, **temperature_spec},
    ]
    if level == "pilot":
        liters = units.linear_spec("L_per_h")
        lanes.append({"source": "m_dot_f", "title": "Fuel [L/h]", "range": [0, nice_ceiling(fuel_max * liters["scale"])],
                      "digits": 0, **liters})
    else:
        lanes.append({"source": "m_dot_f", "title": "Fuel flow [kg/s]", "range": [0, fuel_max], "digits": 3,
                      **units.linear_spec("none")})
    lanes.append({"source": "m_dot_a", "title": "Air flow [kg/s]",
                  "range": [0, nice_ceiling(AIR_FLOW_HEADROOM * design.m_dot_a)], "digits": 1,
                  **units.linear_spec("none")})
    return lanes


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
        "series": list(theme.SERIES),
        "font": theme.FONT_FAMILY,
        "display": tokens.FONT_DISPLAY,
        "cardinal": tokens.CARDINAL,
        "cardinal_bright": tokens.CARDINAL_BRIGHT,
        "alert": tokens.ALERT,
        "gold": tokens.GOLD,
        "radius": tokens.RADIUS,
    }


def explore_name(key, level):
    """Return how the "Explore ..." button names a part: "the Squeezer", "the compressor"."""
    name, _ = parts.names(key, level)
    return content.fill(content.section("part_page", "explore_name", level), {"name": name[:1].lower() + name[1:]})


def interaction(level, mode="full", focus=None, done=(), shown=None, values=None, exploded=False):
    """Describe the interactive parts for the component (SPEC 15.2).

    Inputs:
        level: "explorer", "pilot" or "engineer" (names, summaries, readings).
        mode: "full" (hover, click to focus, Explore button), "map" (click opens a
            part's page) or "follow" (clicks are taps for Follow the Air).
        focus: the focused (or, on a part page, the current) part, or None.
        done: parts drawn with a "done" outline (Follow the Air).
        shown: the parts that react to the pointer (default: all of them).
        values: numbers the part summaries quote ({r_p}).
        exploded: draw the parts slid apart along the axis (SPEC 14.7.2).
    Output:
        Dict with mode, focus, done, the parts ({name, real, summary, explore_name,
        station_in, station_out}), the fuel-flow unit and the words of the panels.
    """
    words = content.sections("part_page", level)
    fuel = {"explorer": "buckets", "pilot": "L_per_h"}.get(level, "none")
    keys = parts.PART_KEYS if shown is None else tuple(key for key in parts.PART_KEYS if key in shown)
    described = {}
    for key in keys:
        name, real = parts.names(key, level)
        part = parts.PARTS[key]
        described[key] = {
            "name": name,
            "real": real,
            "summary": parts.summary(key, level, values),
            "explore_name": explore_name(key, level),
            "station_in": part.station_in,
            "station_out": part.station_out,
        }
    return {
        "mode": mode if mode in MODES else "full",
        "exploded": bool(exploded),
        "focus": parts.valid_part(focus),
        "done": [key for key in done if key in parts.PARTS],
        "order": list(keys),
        "parts": described,
        "fuel": {**units.linear_spec(fuel), "digits": {"buckets": 1, "L_per_h": 0}.get(fuel, 3)},
        "words": {key[len("engine."):]: value for key, value in words.items() if key.startswith("engine.")},
    }


def build_payload(design, running, samples=None, transient=None, now=0.0, *, level="engineer", panels=None,
                  cycle=None, maps=None, ranges=None, recorder=None, previous=None, fuel_price=None,
                  interactive=None, gauges=True):
    """Assemble everything the component needs.

    Inputs:
        design: EngineInputs at the design settings.
        running: whether the engine is started.
        samples: live_samples() samples to play (None when stopped).
        transient: ui.spool.Transient being played, or None for a steady display.
        now: wall-clock time [s], used to find how far the playback has got.
        level: "explorer", "pilot" or "engineer".
        panels: chart panels (panel_list()); default: the level's panels.
        cycle: live_samples() cycle data (process paths at keyframes) for the charts.
        maps: {"map": live_data.performance_map(), "line": live_data.operating_line()}.
        ranges: live_data.chart_ranges().
        recorder: {"t_now", "window", "history", "lanes"} for the data recorder.
        previous: {"samples", "cycle", "maps", "ranges"} of the state before a
            setting changed; the browser animates from it to the new state.
        fuel_price: US$/US gal for the Pilot cost gauge.
        interactive: interaction() for the clickable parts (default: full mode).
        gauges: False leaves out the gauges (the compact map on the part page).
    Output:
        JSON-serializable dict. Every key is always present (None when unused).
    """
    T0, P0 = ambient_state(design)
    playing = running and transient is not None and samples is not None and len(samples["t"]) > 1
    return {
        "running": bool(running),
        "paused": bool(playing and transient.paused_at is not None),
        "t_offset": spool.elapsed(transient, now) if playing else 0.0,
        "t_end": transient.t_end if playing else 0.0,
        "samples": samples if running else None,
        "cycle": cycle if running else None,
        "ambient": {"T0": _clean(T0), "P0": _clean(P0)},
        "design": {"r_p": design.r_p, "m_dot_design": design.m_dot_a, "T4_max": design.T4,
                   "T_blade_limit": design.T_blade_limit, "T4_idle": T4_IDLE},
        "gauges": gauge_specs(design, level, fuel_price) if gauges else [],
        "heat_scale": [[T, color] for T, color in theme.TEMPERATURE_STOPS],
        "colors": theme_colors(),
        "level": level,
        "vocab": vocabulary(level),
        "panels": panel_list(level) if panels is None else panels,
        "chart_units": chart_units(level),
        "maps": maps,
        "ranges": ranges,
        "recorder": recorder if running else None,
        "previous": previous if running else None,
        "tween_seconds": TWEEN_SECONDS,
        "interactive": interaction(level) if interactive is None else interactive,
    }


def payload_json(payload):
    """Return the payload as the JSON string the component receives (NaN is refused)."""
    return tc_component.payload_json(payload)


def render(payload, key="engine", on_event=parts.handle_engine_event):
    """Draw the component (the only Streamlit call in this module).

    Inputs:
        payload: build_payload() dict.
        key: stable widget key, one per page, so the frame survives reruns.
        on_event: function(event) for clicks on the parts (default: focus a part or
            open its page, ui/parts.py).
    """
    tc_component.show("engine", payload, key, on_event)
