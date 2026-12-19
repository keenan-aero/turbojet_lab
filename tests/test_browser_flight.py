"""Test Flight in a browser: the JavaScript flight physics against the Python reference (SPEC 17.10).

ui/frontend/flight_physics.js has no drawing code, so it runs on an empty page. Both
twins fly the same cases from the same payload; the requirement is agreement within 2 %.
"""

import json
import math
from dataclasses import asdict, replace

import pytest

from analysis import flight_table as ft
from browser import REPO, browser_page
from realworld import aircraft, budget
from realworld import flight_model as fm
from thermo import EngineInputs
from ui.state import INPUT_DEFAULTS

PHYSICS = REPO / "ui" / "frontend" / "flight_physics.js"
JET = aircraft.JET
DEFAULT = EngineInputs(**INPUT_DEFAULTS)
BEST = budget.design_for(DEFAULT, {"blades": "single_crystal_tbc", "quality": "advanced", "stages": "10"})
WITHIN = 0.02  # -, the SPEC 17.10 agreement
RUN = """((payload, start, script, seconds) => {
  const physics = window.TC_FLIGHT_PHYSICS, state = physics.state(start);
  let stallSpeed = null;
  const steps = Math.round(seconds / payload.dt);
  for (let n = 0; n < steps; n++) {
    let now = script[script.length - 1][1];
    for (const row of script) if (state.t < row[0]) { now = row[1]; break; }
    physics.step(payload, state, now, payload.dt, () => 0);
    if (state.stalled && stallSpeed === null) stallSpeed = state.V;
  }
  state.stall_speed = stallSpeed;
  return JSON.stringify(state);
})(%s, %s, %s, %s)"""


@pytest.fixture(scope="module")
def page():
    with browser_page("about:blank") as tab:
        tab.tools.js(PHYSICS.read_text(encoding="utf-8") + "\n;true")
        yield tab


@pytest.fixture(scope="module")
def flights():
    found = {}
    for name, design, engines in (("default", DEFAULT, 1), ("twin", BEST, 2)):
        table = ft.build_table(design, 2.0, grids=ft.GRIDS[:1])
        flight = fm.Flight(JET, table, engines)
        found[name] = (flight, json.dumps(fm.payload(flight, ft.payload(table))))
    return found


def both(page, flight, text, start, script, seconds):
    """Fly a list of (until t, Controls) in both twins; return (Python state, JavaScript state)."""
    sent = json.dumps([[until, asdict(controls)] for until, controls in script])
    theirs = json.loads(page.tools.js(RUN % (text, json.dumps(asdict(start)), sent, seconds)))
    mine = replace(start)
    stall_speed = None

    def pilot(state):
        return next((controls for until, controls in script if state.t < until), script[-1][1])

    for _ in range(round(seconds / fm.DT)):
        fm.step(flight, mine, pilot(mine))
        if mine.stalled and stall_speed is None:
            stall_speed = mine.V
    mine = asdict(mine)
    mine["stall_speed"] = stall_speed
    return mine, theirs


def assert_same(mine, theirs, within=1e-3):
    assert set(mine) == set(theirs)
    for name, value in mine.items():
        if isinstance(value, float) and not isinstance(value, bool):
            assert theirs[name] == pytest.approx(value, rel=within, abs=1e-3), name
        elif not isinstance(value, dict):
            assert theirs[name] == value, name


def test_level_flight_agrees_with_the_reference_and_holds(page, flights):
    flight, text = flights["default"]
    fuel, h, V = 2500.0, 5000.0, 170.0
    power = fm.trim_power(flight, JET.empty_mass + fuel, h, V)
    start = fm.level_state(flight, fuel, h, V, power)
    mine, theirs = both(page, flight, text, start, [(1e9, fm.Controls(throttle=power))], 60)
    assert_same(mine, theirs)
    weight = (JET.empty_mass + theirs["fuel"]) * fm.G
    assert theirs["V"] == pytest.approx(V, rel=WITHIN)
    assert theirs["lift"] + theirs["thrust"] * math.sin(theirs["alpha"]) == pytest.approx(weight, rel=WITHIN)
    assert theirs["thrust"] * math.cos(theirs["alpha"]) == pytest.approx(theirs["drag"], rel=WITHIN)


def test_stall_speed_agrees(page, flights):
    flight, text = flights["default"]
    expected = fm.stall_speed(JET, JET.empty_mass + 1000.0, 2000.0)
    start = fm.level_state(flight, 1000.0, 2000.0, 1.2 * expected, 0.0)
    mine, theirs = both(page, flight, text, start, [(1e9, fm.Controls())], 40)
    assert_same(mine, theirs)
    assert theirs["stall_speed"] == pytest.approx(expected, rel=WITHIN)


def test_steady_climb_rate_agrees(page, flights):
    flight, text = flights["default"]
    fuel, h, V, power = 3000.0, 2000.0, 160.0, 0.5
    expected = fm.climb_rate(flight, JET.empty_mass + fuel, h, V, power)
    start = fm.level_state(flight, fuel, h, V, power)
    start.gamma = start.hold = math.asin(expected / V)
    mine, theirs = both(page, flight, text, start, [(1e9, fm.Controls(throttle=power))], 10)
    assert_same(mine, theirs)
    assert (theirs["h"] - h) / 10.0 == pytest.approx(expected, rel=WITHIN)


def test_a_whole_flight_agrees(page, flights):
    """Take-off, climbing turn, full-speed run into the Mach limiter, dive, and a flameout."""
    flight, text = flights["twin"]
    full = fm.Controls(throttle=1.0)
    script = [(12.0, full), (18.0, replace(full, pitch=0.8)), (40.0, full), (42.0, replace(full, roll=0.6)),
              (60.0, full), (63.0, replace(full, pitch=-0.8)), (200.0, full), (230.0, replace(full, level=True)),
              (1e9, fm.Controls(throttle=0.3, brake=True))]
    mine, theirs = both(page, flight, text, fm.start_on_runway(370.0), script, 420)
    assert mine["fuel"] == 0.0 and not mine["lit"]  # the case really reaches the flameout
    assert mine["h"] > 100.0 or mine["touchdown"]
    assert_same(mine, theirs, within=0.005)


def test_engine_and_display_values_agree(page, flights):
    flight, text = flights["twin"]
    page.tools.js(f"window.payload = {text}; true")
    for node in ((0.0, 0.0, 0.0), (0.37, 4321.0, 211.0), (1.0, 11000.0, 250.0), (0.8, 14000.0, 240.0)):
        theirs = page.tools.js("[TC_FLIGHT_PHYSICS.engineAt(payload.engine, payload.atmosphere, %f, %f, %f),"
                               " TC_FLIGHT_PHYSICS.detailAt(payload.engine, %f, %f, %f)]" % (node * 2))
        point, detail = flight.table.at(*node), flight.table.detail_at(*node)
        for name in ("thrust", "m_dot_a", "m_dot_f", "T4"):
            assert theirs[0][name] == pytest.approx(getattr(point, name), rel=1e-4)
        for name, value in detail.items():
            assert theirs[1][name] == pytest.approx(value, rel=1e-3, abs=1e-4)


def test_no_script_errors(page):
    assert page.tools.errors == []
