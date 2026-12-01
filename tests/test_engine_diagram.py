"""Tests for ui/engine_diagram.py and its browser script (SPEC 8.2 and Rev 3).

The script itself runs in the browser; these tests check the data it receives and
that every field the script reads is present, so Python and JavaScript cannot drift
apart unnoticed.
"""

import json
import math
import re

import numpy as np
import pytest

from thermo import EngineInputs, run_cycle
from thermo.engine import STATION_IDS
from ui import engine_diagram, spool, theme
from ui.operating import operating_inputs

NOW = 5000.0  # s, arbitrary wall-clock time
SCRIPT = engine_diagram.SCRIPT


@pytest.fixture(scope="module")
def spool_up():
    design = EngineInputs()
    transient = spool.follow_command(None, 1.0, design.T4, 2.0, NOW)
    return design, transient, engine_diagram.playback_samples(design, transient)


def test_samples_cover_the_playback_with_consistent_columns(spool_up):
    _, transient, samples = spool_up
    count = spool.sample_count(transient)
    assert len(samples["t"]) == count
    assert samples["t"][0] == 0.0
    assert samples["t"][-1] == pytest.approx(transient.t_end)
    for name, column in samples.items():
        if name != "stations":
            assert len(column) == count, name
    for key in STATION_IDS:
        for field in ("T", "P", "V", "v"):
            assert len(samples["stations"][key][field]) == count


def test_playback_starts_at_idle_and_ends_exactly_on_the_steady_point(spool_up):
    design, _, samples = spool_up
    idle = run_cycle(operating_inputs(design, 0))
    steady = run_cycle(operating_inputs(design, 100))
    assert samples["stations"]["4"]["T"][0] == pytest.approx(idle.stations["4"].T)
    assert samples["thrust"][0] == pytest.approx(idle.performance.thrust / 1000.0, rel=1e-5)
    assert samples["stations"]["4"]["T"][-1] == pytest.approx(steady.stations["4"].T)
    assert samples["thrust"][-1] == pytest.approx(steady.performance.thrust / 1000.0, rel=1e-5)
    assert samples["tsfc"][-1] == pytest.approx(steady.performance.tsfc_g_per_kN_s, rel=1e-5)


def test_spool_up_is_monotonic_and_glow_follows_fuel_flow(spool_up):
    _, _, samples = spool_up
    for name in ("thrust", "m_dot_f", "m_dot_a", "glow", "spool"):
        assert np.all(np.diff(samples[name]) >= -1e-9), name
    assert all(0.0 <= value <= 1.0 for value in samples["glow"])
    assert samples["spool"][0] == pytest.approx(0.4) and samples["spool"][-1] == pytest.approx(1.0)


def test_steady_samples_are_one_point():
    samples = engine_diagram.steady_samples(EngineInputs(), 0.5)
    assert samples["t"] == [0.0]
    assert samples["throttle"] == [0.5]


def test_payload_is_strict_json_with_no_nan():
    design = EngineInputs(T4=760.0)  # below the no-thrust T4: V6 = 0 and TSFC undefined
    samples = engine_diagram.steady_samples(design, 1.0)
    payload = engine_diagram.build_payload(design, True, samples, None, NOW)
    text = json.dumps(payload, allow_nan=False)
    assert "NaN" not in text
    assert samples["tsfc"] == [None]


def test_playing_and_paused_payloads(spool_up):
    design, transient, samples = spool_up
    playing = engine_diagram.build_payload(design, True, samples, transient, NOW + 3.0)
    assert playing["t_offset"] == pytest.approx(3.0)
    assert playing["t_end"] == pytest.approx(transient.t_end)
    assert not playing["paused"]
    paused = engine_diagram.build_payload(design, True, samples, spool.pause(transient, NOW + 2.0), NOW + 60.0)
    assert paused["paused"] and paused["t_offset"] == pytest.approx(2.0)


def test_stopped_payload_shows_ambient_only():
    design = EngineInputs(altitude=11000.0)
    payload = engine_diagram.build_payload(design, running=False, now=NOW)
    assert payload["running"] is False and payload["samples"] is None
    assert payload["ambient"]["T0"] == pytest.approx(216.65)


def test_gauges_mark_the_blade_limit():
    design = EngineInputs(T_blade_limit=1600.0, m_dot_a=80.0)
    thrust, T4, fuel, pressure_ratio, tsfc = engine_diagram.gauge_specs(design)
    assert T4["threshold"] == 1600.0
    assert T4["bands"][0]["from"] == 1550.0 and T4["bands"][1]["from"] == 1600.0
    assert T4["range"][1] >= 1600.0 + engine_diagram.T4_GAUGE_HEADROOM
    assert thrust["range"][1] >= 1.4 * 80.0
    assert fuel["range"][1] >= 0.05 * 80.0


def test_heat_scale_matches_the_t_s_chart():
    payload = engine_diagram.build_payload(EngineInputs(), running=False, now=NOW)
    assert payload["heat_scale"] == [[T, color] for T, color in theme.TEMPERATURE_STOPS]


def test_payload_is_sent_as_strict_json_and_never_embedded_in_html():
    payload = engine_diagram.build_payload(EngineInputs(), running=False, now=NOW)
    payload["design"]["note"] = "</script><script>alert(1)</script>"
    text = engine_diagram.payload_json(payload)
    assert json.loads(text) == payload  # the browser JSON.parses it; it is never written into the page's HTML
    with pytest.raises(ValueError):
        engine_diagram.payload_json({"bad": float("nan")})  # NaN is not valid JSON for the browser


def test_component_page_loads_the_scripts_in_order():
    page = (engine_diagram.SCRIPT_DIR / "index.html").read_text(encoding="utf-8")
    sources = re.findall(r'<script src="([\w.]+)"></script>', page)
    assert sources[: len(engine_diagram.SCRIPT_FILES)] == list(engine_diagram.SCRIPT_FILES)
    assert sources[-2:] == ["bridge.js", "host.js"]  # the Streamlit link and the mount logic come last
    for name in sources:
        assert (engine_diagram.SCRIPT_DIR / name).is_file(), name


# --- Contract between the payload and the browser script -------------------------------------------


def test_every_payload_field_the_script_reads_exists(spool_up):
    design, transient, samples = spool_up
    payload = engine_diagram.build_payload(design, True, samples, transient, NOW)
    for key in set(re.findall(r"DATA\.(\w+)", SCRIPT)):
        assert key in payload, key
    for key in set(re.findall(r"DATA\.design\.(\w+)", SCRIPT)):
        assert key in payload["design"], key
    for key in set(re.findall(r"DATA\.ambient\.(\w+)", SCRIPT)):
        assert key in payload["ambient"], key
    for key in set(re.findall(r"COLORS\.(\w+)", SCRIPT)):
        assert key in payload["colors"], key
    scalar_fields = re.search(r"var SCALAR_FIELDS = \[([^\]]*)\]", SCRIPT).group(1)
    for name in re.findall(r'"(\w+)"', scalar_fields):
        assert name in samples, name
    assert "valid" in samples and "t" in samples


def test_script_station_layout_matches_the_model():
    ids = re.search(r"var STATION_IDS = \[([^\]]*)\]", SCRIPT).group(1)
    assert re.findall(r'"(\w+)"', ids) == list(STATION_IDS)
    positions = dict(re.findall(r'"(\d)": (\d+)', re.search(r"var STATION_X = \{([^}]*)\}", SCRIPT).group(1)))
    x = [int(positions[key]) for key in STATION_IDS]
    assert x == sorted(x)


def test_script_draws_a_converging_diverging_nozzle_and_no_shock_diamonds():
    casing = [tuple(map(float, point)) for point in re.findall(r"\[(\d+), (\d+)\]", SCRIPT.split("var CASING = ")[1].split(";")[0])]
    x6 = 880.0
    nozzle = [(x, r) for x, r in casing if x >= 760.0]
    throat = min(nozzle, key=lambda point: point[1])
    assert nozzle[0][1] > throat[1] < nozzle[-1][1]  # converges to a throat, then diverges
    assert nozzle[-1][0] == x6
    assert re.search(r"function\s+\w*(diamond|shock)", SCRIPT, re.IGNORECASE) is None  # ideal expansion: none drawn


def test_script_is_ascii_for_the_source_pdf():
    assert all(ord(character) < 128 for character in SCRIPT)


def test_finite_helper():
    assert engine_diagram._clean(math.nan) is None
    assert engine_diagram._clean(1.23456789) == 1.23457
    assert engine_diagram.nice_ceiling(70.0) == 100.0 and engine_diagram.nice_ceiling(2.5) == 5.0
