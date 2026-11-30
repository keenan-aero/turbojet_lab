"""Data for the live charts beyond the playback samples (SPEC 14.6). Pure, no Streamlit.

 - performance_map(): specific thrust and TSFC against pressure ratio for a family
   of turbine inlet temperatures (investigation 1 as a live chart). Both are per
   unit of air flow, so they do not depend on the spool's air flow: the "you are
   here" marker, placed at the current sample's own values, sits exactly where the
   current r_p and T4 are on this map.
 - operating_line(): thrust and TSFC against throttle from idle to full, through
   ui.operating.operating_inputs. Every playback sample uses the same
   quasi_steady_inputs, so the marker rides along this line as the engine spools.
 - chart_ranges(): fixed axis ranges covering idle to full throttle, so the cycle
   visibly grows inside still axes during a spool-up.
Every number is a run_cycle result; the browser only draws and interpolates.
"""

import math
from dataclasses import replace

import numpy as np

from thermo import run_cycle
from thermo.engine import COMPONENT_NAMES, IDEAL_POINT_IDS, STATION_IDS
from ui.operating import operating_inputs
from ui.plots import energy_flows

MAP_R_P = tuple(float(value) for value in np.arange(2.0, 40.0 + 1e-9, 0.5))  # -, SPEC 4.2 range
MAP_T4 = (1000.0, 1200.0, 1400.0, 1600.0, 1800.0)  # K, the curve family
OPERATING_LINE_THROTTLE = tuple(float(value) for value in np.arange(0.0, 100.0 + 1e-9, 2.0))  # %
ENVELOPE_THROTTLE = (0.0, 25.0, 50.0, 75.0, 100.0)  # %, settings that bound the chart axes
MAP_TSFC_SPAN = 2.5  # -, TSFC map axis tops out at this multiple of the lowest TSFC (near zero thrust it diverges)
LINEAR_PAD = 0.06  # -, fraction of the span added on each side of a linear axis
LOG_PAD = 1.25  # -, factor beyond the extremes of a log axis
N_PER_KN = 1000.0  # N/kN
SIGNIFICANT_DIGITS = 6


def _clean(value):
    """Return a JSON-safe rounded number, or None for missing, NaN or infinite values."""
    if value is None:
        return None
    value = float(value)
    if not math.isfinite(value):
        return None
    return float(f"{value:.{SIGNIFICANT_DIGITS}g}")


def _positive(value):
    """Return a cleaned value if it is a positive number, else None."""
    value = _clean(value)
    return value if value is not None and value > 0.0 else None


def performance_map(design):
    """Return the specific-thrust and TSFC map against pressure ratio.

    Input:
        design: EngineInputs at the design settings (design.T4 = maximum T4).
    Output:
        dict: r_p [-]; T4 [K] (MAP_T4 plus design.T4); specific_thrust [N*s/kg] and
        tsfc [g/(kN*s)] as one list per T4 (None where undefined: TSFC needs positive
        thrust); highlight = index of the design.T4 curve; ranges for both axes.
    Equation:
        Each point is run_cycle(design with that r_p and T4).
    """
    family = sorted(set(MAP_T4) | {float(design.T4)})
    specific, tsfc = [], []
    for T4 in family:
        results = [run_cycle(replace(design, r_p=r_p, T4=T4)) for r_p in MAP_R_P]
        specific.append([_clean(result.performance.specific_thrust) for result in results])
        tsfc.append([
            _positive(result.performance.tsfc_g_per_kN_s) if result.performance.thrust > 0.0 else None
            for result in results
        ])
    finite_tsfc = [value for row in tsfc for value in row if value is not None]
    lowest_tsfc = min(finite_tsfc, default=1.0)
    return {
        "r_p": list(MAP_R_P),
        "T4": family,
        "specific_thrust": specific,
        "tsfc": tsfc,
        "highlight": family.index(float(design.T4)),
        "ranges": {
            "specific_thrust": _linear_range([v for row in specific for v in row if v is not None], floor=0.0),
            # TSFC grows without bound as thrust falls to zero, so the axis stops at MAP_TSFC_SPAN
            # times the lowest value and steeper curve ends leave the top of the chart.
            "tsfc": _linear_range([value for value in finite_tsfc if value <= MAP_TSFC_SPAN * lowest_tsfc], floor=0.0),
        },
    }


def operating_line(design):
    """Return thrust and TSFC against throttle from idle to full.

    Input:
        design: EngineInputs at the design settings.
    Output:
        dict: throttle [%], thrust [kN], tsfc [g/(kN*s)] (None where undefined), ranges.
    Equation:
        Each point is run_cycle(operating_inputs(design, throttle)) (SPEC 5).
    """
    results = [run_cycle(operating_inputs(design, throttle)) for throttle in OPERATING_LINE_THROTTLE]
    thrust = [_clean(result.performance.thrust / N_PER_KN) for result in results]
    tsfc = [
        _positive(result.performance.tsfc_g_per_kN_s) if result.performance.thrust > 0.0 else None
        for result in results
    ]
    return {
        "throttle": list(OPERATING_LINE_THROTTLE),
        "thrust": thrust,
        "tsfc": tsfc,
        "ranges": {
            "thrust": _linear_range([value for value in thrust if value is not None], floor=0.0),
            "tsfc": _linear_range([value for value in tsfc if value is not None], floor=0.0),
        },
    }


def _linear_range(values, floor=None):
    """Return [low, high] covering values with LINEAR_PAD on each side (low not below floor)."""
    values = [value for value in values if value is not None and math.isfinite(value)]
    if not values:
        return [0.0, 1.0]
    low, high = min(values), max(values)
    span = high - low if high > low else max(abs(high), 1.0)
    low, high = low - LINEAR_PAD * span, high + LINEAR_PAD * span
    if floor is not None:
        low = max(low, floor)
    return [_clean(low), _clean(high)]


def _log_range(values):
    """Return [low, high] covering positive values with LOG_PAD beyond each end."""
    values = [value for value in values if value is not None and math.isfinite(value) and value > 0.0]
    if not values:
        return [1.0, 10.0]
    return [_clean(min(values) / LOG_PAD), _clean(max(values) * LOG_PAD)]


def _state_points(result):
    """Return every (T, P, s, v) state of a result: stations, ideal points and process paths."""
    points = [(station.T, station.P, station.s, station.v) for station in (result.stations[k] for k in STATION_IDS)]
    points += [(point.T, point.P, point.s, point.v) for point in (result.ideal_points[k] for k in IDEAL_POINT_IDS)]
    for name in COMPONENT_NAMES:
        path = result.paths[name]
        points += list(zip(path.T, path.P, path.s, path.v))
    return [point for point in points if all(value is not None and math.isfinite(value) for value in point)]


def chart_ranges(design):
    """Return axis ranges for the cycle charts, covering idle to full throttle.

    Input:
        design: EngineInputs at the design settings.
    Output:
        dict: ts {s, T}, pv {v, P} (log), along {T, P}, energy {max [kW]}.
    """
    results = [run_cycle(operating_inputs(design, throttle)) for throttle in ENVELOPE_THROTTLE]
    points = [point for result in results for point in _state_points(result)]
    temperatures = [point[0] for point in points]
    pressures = [point[1] for point in points]
    fuel = [energy_flows(result)["fuel"] for result in results]
    return {
        "ts": {"s": _linear_range([point[2] for point in points]), "T": _linear_range(temperatures, floor=0.0)},
        "pv": {"v": _log_range([point[3] for point in points]), "P": _log_range(pressures)},
        "along": {"T": _linear_range(temperatures, floor=0.0), "P": _linear_range(pressures + [0.0], floor=0.0)},
        "energy": {"max": _clean(max([value for value in fuel if math.isfinite(value)], default=1.0))},
    }
