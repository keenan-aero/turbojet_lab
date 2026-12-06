"""Tests for the live-chart data sent to the browser (SPEC 14.6 and 14.9).

The charts are drawn in the browser, but every number they show is computed here.
These tests recompute the arrays with run_cycle at sampled times, check the maps and
the operating line, and check the contract between the payload and the scripts.
"""

import json
import re
from dataclasses import asdict, replace

import pytest

from thermo import EngineInputs, run_cycle
from thermo.constants import SCRIPTED_THROTTLE_SCHEDULE
from thermo.dynamics import quasi_steady_inputs
from thermo.engine import COMPONENT_NAMES, IDEAL_POINT_IDS, STATION_IDS
from ui import engine_diagram, live_data, recorder, spool
from ui.operating import operating_inputs
from ui.plots import energy_flows

NOW = 5000.0  # s, arbitrary wall-clock time
SCRIPT = engine_diagram.SCRIPT
REL = 1e-5  # payload numbers are rounded to 6 significant digits
MAX_SCRIPTED_PAGE_BYTES = 900_000  # bytes, the page re-sent on each rerun during the scripted run


@pytest.fixture(scope="module")
def spool_up():
    design = EngineInputs()
    transient = spool.follow_command(None, 1.0, design.T4, 2.0, NOW)
    times, throttles, T4_values = engine_diagram._playback_inputs(design, transient)
    samples, cycle = engine_diagram.live_playback(design, transient)
    return design, transient, T4_values, samples, cycle


def sampled(count):
    return sorted({0, count // 4, count // 2, (3 * count) // 4, count - 1})


# --- The arrays match run_cycle at sampled times (SPEC 14.9) -----------------------------------------------


def test_playback_samples_match_run_cycle(spool_up):
    design, _, T4_values, samples, _ = spool_up
    for index in sampled(len(samples["t"])):
        result = run_cycle(quasi_steady_inputs(design, T4_values[index]))
        performance = result.performance
        assert samples["thrust"][index] == pytest.approx(performance.thrust / 1000.0, rel=REL)
        assert samples["m_dot_f"][index] == pytest.approx(result.m_dot_f, rel=REL)
        assert samples["specific_thrust"][index] == pytest.approx(performance.specific_thrust, rel=REL)
        assert samples["eta_th"][index] == pytest.approx(performance.eta_th, rel=REL)
        assert samples["heat_input"][index] == pytest.approx(performance.heat_input_rate, rel=REL)
        flows = energy_flows(result)
        for name in engine_diagram.ENERGY_FIELDS:
            assert samples[f"energy_{name}"][index] == pytest.approx(flows[name], rel=REL, abs=1e-6), name
        for key in STATION_IDS:
            for field in engine_diagram.STATION_FIELDS:
                expected = getattr(result.stations[key], field)
                assert samples["stations"][key][field][index] == pytest.approx(expected, rel=REL, abs=1e-9), (key, field)


def test_keyframe_paths_and_ideal_points_match_run_cycle(spool_up):
    design, _, T4_values, samples, cycle = spool_up
    count = len(samples["t"])
    assert cycle["index"][0] == 0 and cycle["index"][-1] == count - 1
    assert len(cycle["index"]) <= engine_diagram.MAX_KEYFRAMES + 1
    for k in (0, len(cycle["index"]) // 2, len(cycle["index"]) - 1):
        result = run_cycle(quasi_steady_inputs(design, T4_values[cycle["index"][k]]))
        for name in COMPONENT_NAMES:
            path = result.paths[name]
            picked = engine_diagram.path_point_indices(len(path.T))
            assert len(picked) <= engine_diagram.PATH_POINTS_SENT
            for field in engine_diagram.IDEAL_FIELDS:
                sent = cycle["paths"][name][field][k]
                assert sent == pytest.approx([getattr(path, field)[i] for i in picked], rel=REL, abs=1e-9)
        for key in IDEAL_POINT_IDS:
            point = result.ideal_points[key]
            for field in engine_diagram.IDEAL_FIELDS:
                assert cycle["ideal"][key][field][k] == pytest.approx(getattr(point, field), rel=REL, abs=1e-9)


def test_energy_split_closes_at_every_sample(spool_up):
    _, _, _, samples, _ = spool_up
    for index in range(len(samples["t"])):
        parts = sum(samples[f"energy_{name}"][index] for name in ("jet_kinetic", "exhaust_heat", "combustion_loss",
                                                                     "shaft_loss"))
        assert parts == pytest.approx(samples["energy_fuel"][index], rel=1e-4)


def test_the_cycle_grows_as_the_engine_spools_up(spool_up):
    _, _, _, samples, cycle = spool_up
    first, last = cycle["paths"]["combustor"]["T"][0], cycle["paths"]["combustor"]["T"][-1]
    assert max(last) > max(first) + 400.0  # T4 rises from 900 K to 1400 K
    assert samples["throttle_equiv"][0] == pytest.approx(0.0) and samples["throttle_equiv"][-1] == pytest.approx(1.0)


# --- Performance maps and the operating line --------------------------------------------------------------


@pytest.fixture(scope="module")
def maps():
    design = EngineInputs(r_p=16.0, T4=1500.0)
    return design, live_data.performance_map(design), live_data.operating_line(design)


def test_performance_map_points_are_run_cycle_results(maps):
    design, curve_map, _ = maps
    assert 1500.0 in curve_map["T4"] and curve_map["T4"][curve_map["highlight"]] == 1500.0
    for k, T4 in enumerate(curve_map["T4"]):
        for i in (0, 20, len(curve_map["r_p"]) - 1):
            result = run_cycle(replace(design, r_p=curve_map["r_p"][i], T4=T4))
            assert curve_map["specific_thrust"][k][i] == pytest.approx(result.performance.specific_thrust, rel=REL)
            if result.performance.thrust > 0.0:
                assert curve_map["tsfc"][k][i] == pytest.approx(result.performance.tsfc_g_per_kN_s, rel=REL)
            else:
                assert curve_map["tsfc"][k][i] is None


def test_map_marker_is_exact_during_a_spool_up(spool_up):
    """Specific thrust and TSFC do not depend on air flow, so the marker sits on the map at its own T4."""
    design, _, T4_values, samples, _ = spool_up
    index = len(samples["t"]) // 3
    on_map = run_cycle(replace(design, T4=T4_values[index]))  # design air flow, not the spool's
    assert samples["specific_thrust"][index] == pytest.approx(on_map.performance.specific_thrust, rel=REL)
    assert samples["tsfc"][index] == pytest.approx(on_map.performance.tsfc_g_per_kN_s, rel=REL)


def test_operating_line_matches_run_cycle_and_the_marker_rides_on_it(spool_up, maps):
    design, _, line = maps
    for i in (0, 10, len(line["throttle"]) - 1):
        result = run_cycle(operating_inputs(design, line["throttle"][i]))
        assert line["thrust"][i] == pytest.approx(result.performance.thrust / 1000.0, rel=REL)
    design, _, _, samples, _ = spool_up
    for index in sampled(len(samples["t"])):
        throttle = 100.0 * samples["throttle_equiv"][index]
        assert samples["thrust"][index] == pytest.approx(
            run_cycle(operating_inputs(design, throttle)).performance.thrust / 1000.0, rel=1e-4
        )


def test_tsfc_map_axis_stops_before_the_zero_thrust_spike(maps):
    _, curve_map, _ = maps
    lowest = min(value for row in curve_map["tsfc"] for value in row if value is not None)
    assert curve_map["ranges"]["tsfc"][1] <= live_data.MAP_TSFC_SPAN * lowest * (1 + 2 * live_data.LINEAR_PAD)


def test_chart_ranges_cover_idle_to_full_throttle():
    design = EngineInputs(altitude=8000.0, V0=200.0)
    ranges = live_data.chart_ranges(design)
    for throttle in (0.0, 100.0):
        result = run_cycle(operating_inputs(design, throttle))
        for key in STATION_IDS:
            station = result.stations[key]
            assert ranges["ts"]["T"][0] <= station.T <= ranges["ts"]["T"][1]
            assert ranges["ts"]["s"][0] <= station.s <= ranges["ts"]["s"][1]
            assert ranges["pv"]["P"][0] <= station.P <= ranges["pv"]["P"][1]
            assert ranges["pv"]["v"][0] <= station.v <= ranges["pv"]["v"][1]
        assert ranges["energy"]["max"] >= energy_flows(result)["fuel"] * (1 - REL)


# --- Animation after a setting change (SPEC 14.6 item 4) --------------------------------------------------


def test_tween_source_is_the_old_design_at_the_current_T4():
    design = EngineInputs()
    transient = spool.follow_command(None, 1.0, design.T4, 2.0, NOW)
    old = EngineInputs(r_p=20.0)
    samples, cycle = engine_diagram.state_at(old, transient, 3.0)
    result = run_cycle(quasi_steady_inputs(old, spool.T4_at(transient, 3.0)))
    assert samples["thrust"] == [pytest.approx(result.performance.thrust / 1000.0, rel=REL)]
    assert cycle["index"] == [0]


# --- The payload and the scripts ------------------------------------------------------------------------------


def full_payload(design, transient, level="engineer"):
    """Return a payload with every optional part filled in, as engine_view builds it."""
    samples, cycle = engine_diagram.live_playback(design, transient)
    log, _ = recorder.update((), tuple(sorted(asdict(design).items())), transient, NOW)
    old_samples, old_cycle = engine_diagram.state_at(replace(design, r_p=14.0), transient, 1.0)
    maps = {"map": live_data.performance_map(design), "line": live_data.operating_line(design)}
    ranges = live_data.chart_ranges(design)
    return engine_diagram.build_payload(
        design, True, samples, transient, NOW + 2.0, level=level, cycle=cycle, maps=maps, ranges=ranges,
        recorder={"t_now": 2.0, "window": recorder.WINDOW, "history": recorder.history(log, NOW + 2.0),
                  "lanes": engine_diagram.recorder_lanes(design, level)},
        previous={"samples": old_samples, "cycle": old_cycle, "maps": maps, "ranges": ranges},
    )


def test_every_field_the_scripts_read_is_in_the_payload(spool_up):
    design, transient, _, _, _ = spool_up
    payload = full_payload(design, transient)
    for key in set(re.findall(r"DATA\.(\w+)", SCRIPT)):
        assert key in payload, key
    for group in ("design", "ambient", "recorder", "vocab", "chart_units"):
        for key in set(re.findall(rf"DATA\.{group}\.(\w+)", SCRIPT)):
            assert key in payload[group], (group, key)
    for key in set(re.findall(r"COLORS\.(\w+)", SCRIPT)):
        assert key in payload["colors"], key
    assert set(payload["ranges"]) == {"ts", "pv", "along", "energy"}
    assert set(payload["maps"]) == {"map", "line"} and set(payload["previous"]) == {"samples", "cycle", "maps", "ranges"}
    for lane in payload["recorder"]["lanes"]:
        assert lane["source"] in recorder.FIELDS and {"scale", "offset", "range", "title"} <= set(lane)
    painters = set(re.findall(r"^    (\w+): ", SCRIPT.split("var DRAW = {")[1].split("};")[0], re.MULTILINE))
    assert {panel for panel in engine_diagram.PANEL_TITLES} == painters  # every panel has a painter
    for field in re.findall(r"sample\.(energy_\w+|specific_thrust|eta_\w+|heat_input|throttle_equiv)", SCRIPT):
        assert field in payload["samples"], field
    json.dumps(payload, allow_nan=False)


def test_scripts_are_joined_ascii_and_define_one_station_list():
    for name in engine_diagram.SCRIPT_FILES:
        text = (engine_diagram.SCRIPT_DIR / name).read_text(encoding="utf-8")
        assert text.isascii(), name
    assert SCRIPT.index("window.TC = ") < SCRIPT.index("window.LiveCharts = ") < SCRIPT.index("var CASING = ")
    assert SCRIPT.count("var STATION_IDS = ") == 1


def test_scripted_run_payload_stays_small():
    design = EngineInputs()
    transient = spool.new_transient(SCRIPTED_THROTTLE_SCHEDULE, spool.idle_T4(design.T4), design.T4, 2.0, NOW)
    payload = engine_diagram.payload_json(full_payload(design, transient))  # what each rerun sends
    assert len(payload.encode("utf-8")) < MAX_SCRIPTED_PAGE_BYTES


def test_panels_follow_the_level():
    def ids(level, **options):
        return [panel["id"] for panel in engine_diagram.panel_list(level, **options)]

    assert ids("engineer") == [panel for panel in engine_diagram.PANEL_TITLES if panel != "part"]
    assert ids("pilot") == ["along", "energy", "recorder"]
    assert ids("pilot", show=("ts",)) == ["ts", "along", "energy", "recorder"]
    assert ids("explorer") == []
    assert "energy" not in ids("engineer", hide=("energy",))
    assert ids("pilot", show=("part",)) == ["along", "energy", "recorder", "part"]  # the part pages' panel


def test_pilot_recorder_and_charts_use_celsius():
    lanes = engine_diagram.recorder_lanes(EngineInputs(), "pilot")
    T4 = next(lane for lane in lanes if lane["source"] == "T4")
    assert T4["offset"] == -273.15 and T4["range"][0] % 100 == 0
    assert engine_diagram.chart_units("pilot")["T"]["label"] == "\u00b0C"
    assert engine_diagram.chart_units("engineer")["T"] == {"scale": 1.0, "offset": 0.0, "label": "K"}


# --- Point-to-point drawing (SPEC 16.5) ----------------------------------------------------------------


def test_cycle_diagrams_are_traced_point_to_point():
    charts = (engine_diagram.SCRIPT_DIR / "live_charts.js").read_text(encoding="ascii")
    engine = (engine_diagram.SCRIPT_DIR / "engine_diagram.js").read_text(encoding="ascii")
    # the engine passes the steady state the playback ends on; the charts trace that cycle
    assert "sampleAt(SAMPLES, DATA.cycle, DATA.t_end)" in engine and "target: TARGET" in engine
    assert "updateTrace(info.target)" in charts
    # processes in air order, each state appearing as the pen reaches it
    assert 'var STATION_AT = { "0": 0, "2": 1, "3": 2, "4": 3, "5": 4, "6": 5 }' in charts
    assert '"diffuser", "compressor", "combustor", "turbine", "nozzle"' in charts
    # ghost, replay, speeds, reduced motion and the browser-check hook
    for needle in ("trace.ghost", "replayTrace", "TRACE_SPEEDS = [0.5, 1, 2]", "prefers-reduced-motion", "state.trace"):
        assert needle in charts, needle


def test_cycle_diagrams_never_animate_their_axes():
    # Final round, task 3: the T-s, P-v and through-the-engine axes are fixed when a drawing starts
    # (chartAxes), never blended from the previous payload; the other charts may still glide.
    charts = (engine_diagram.SCRIPT_DIR / "live_charts.js").read_text(encoding="ascii")
    for name, end in (("function drawCycle(", "function polylineLength("), ("function drawAlong(", "function energyText(")):
        body = charts[charts.index(name):charts.index(end)]
        assert "chartAxes()" in body and 'current("ranges"' not in body, name
        assert "spoolingSample(info)" in body and "info.sample.stations" not in body, name  # live dots are not blended
    # wait for the changes to stop, hash the path data, keep a finished drawing across pages, and let the
    # "Animate drawing" toggle override reduced motion
    for needle in ("TRACE_DEBOUNCE_MS = 250", "function cycleSignature(", "sessionStorage", "Animate drawing",
                   "function penPosition(", "function processShares(", "function fitAxes("):
        assert needle in charts, needle


def test_the_traced_target_is_the_steady_point(spool_up):
    design, transient, _, samples, cycle = spool_up
    last = cycle["index"][-1]
    assert last == len(samples["t"]) - 1  # the final keyframe is the end of the playback
    steady = run_cycle(quasi_steady_inputs(design, design.T4))  # full throttle, settled
    assert samples["stations"]["4"]["T"][last] == pytest.approx(steady.stations["4"].T, rel=1e-12)
    assert cycle["paths"]["turbine"]["T"][-1][-1] == pytest.approx(steady.stations["5"].T, abs=0.006)  # 0.01 K rounding
