"""Test Flight in a real browser (SPEC 17.6, 17.10): frames, controls, messages and reruns.

Runs headless with software 3D, which draws only a few frames per second, so nothing here
measures smoothness. Long stretches are flown with __flight.advance(), which runs the same
fixed steps as the frames do.
"""

import json
import os
import time

import pytest

from browser import open_app
from realworld import aircraft
from thermo import EngineInputs
from thermo.constants import SPOOL_TAU_DEFAULT
from ui import flight, levels
from ui.state import INPUT_DEFAULTS

FRAME = ("Array.from(document.querySelectorAll('iframe')).map(f => f.contentWindow)"
         ".find(w => { try { return w && w.__flight; } catch (e) { return false; } })")
HERE = f"({FRAME}).__flight"
SIZE = (1000, 900)  # px; small, because the software renderer is slow
SHOTS = os.environ.get("TC_SHOTS")
PAYLOAD = flight.flight_payload(EngineInputs(**INPUT_DEFAULTS), SPOOL_TAU_DEFAULT, 1, aircraft.JET.fuel_max / 2, levels.PILOT)
PAYLOAD["font"] = "serif"  # a harmless difference, so that the browser does not skip it


class Cockpit:
    """The flight on the page, with the steps the tests share."""

    def __init__(self, page):
        self.page = page

    def js(self, script):
        return self.page.tools.js(script)

    def open(self, level):
        self.page.open(f"/test_flight?level={level}", ready=f"!!({FRAME})")
        self.js(f"({FRAME}).frameElement.scrollIntoView({{block: 'center'}})")

    def start(self):
        """Press Start with a real click, so the keyboard goes to the flight."""
        spot = json.loads(self.js(
            f"(() => {{ const w = {FRAME}, f = w.frameElement.getBoundingClientRect(),"
            " b = w.document.querySelector('.go').getBoundingClientRect();"
            " return JSON.stringify([f.left + b.left + b.width / 2, f.top + b.top + b.height / 2]); })()"))
        for kind in ("mousePressed", "mouseReleased"):
            self.page.mouse(kind, *spot)
        self.until("!game.paused && game.started")

    def get(self, expression):
        """Evaluate an expression that may use `game`, `s` (the state) and `flight`."""
        return json.loads(self.js(f"(() => {{ const flight = {HERE}, game = flight.game, s = flight.state;"
                                  f" return JSON.stringify({expression}); }})()"))

    def until(self, expression, timeout=20):
        self.page.until(f"(() => {{ const flight = {HERE}, game = flight.game, s = flight.state; return {expression}; }})()", timeout)

    def put(self, seconds=0.0, **values):
        """Place the aircraft somewhere, then fly for some seconds."""
        throttle = values.pop("throttle", 1.0)
        self.js(f"(() => {{ const flight = {HERE}; Object.assign(flight.state, {json.dumps(values)});"
                f" flight.game.controls.throttle = {throttle}; flight.advance({seconds}); }})()")

    def hold(self, key, expression):
        """Hold a key until the expression is true."""
        self.page.key(key, kinds=("keyDown",))
        try:
            self.until(expression)
        finally:
            self.page.key(key, kinds=("keyUp",))

    def note(self, text):
        self.until(f"flight.notes().some(n => n.indexOf({json.dumps(text)}) >= 0)")

    def shot(self, name):
        if SHOTS:
            time.sleep(0.6)
            self.page.screenshot(f"{SHOTS}/{name}.png")


@pytest.fixture(scope="module")
def page():
    with open_app(webgl=True, size=SIZE) as opened:
        yield opened


@pytest.fixture
def cockpit(page):
    view = Cockpit(page)
    view.open("pilot")
    view.start()
    yield view
    assert page.exceptions() == 0
    assert page.tools.errors == []


AIR = {"on_ground": False, "gamma": 0.0, "hold": 0.0, "bank": 0.0}


def test_frames_advance_and_the_readout_matches_the_physics(cockpit):
    first = cockpit.get("game.frames")
    cockpit.until(f"game.frames > {first + 3}")
    cockpit.put(2.0, h=1500.0, V=150.0, power=1.0, **AIR)
    cockpit.get("(game.paused = true)")
    frames = cockpit.get("game.frames")
    cockpit.until(f"game.frames > {frames + 1}")
    read, state, throttle = cockpit.get("[flight.read(), s, game.controls.throttle]")
    number = {key: float(text.replace(",", "")) for key, text in read.items()}
    assert number["V"] == pytest.approx(state["V"] * 3.6, abs=0.51)
    assert number["h"] == pytest.approx(state["h"], abs=0.51)
    assert number["thrust"] == pytest.approx(state["thrust"] / 1000, abs=0.051)
    assert number["fuel"] == pytest.approx(state["fuel"], abs=0.51)
    assert number["throttle"] == pytest.approx(throttle * 100, abs=0.51)


def test_every_key_changes_the_flight(cockpit):
    cockpit.hold("w", "game.controls.throttle > 0.3 && s.V > 0.2")
    cockpit.hold("s", "game.controls.throttle === 0")
    cockpit.hold(" ", "game.controls.brake")
    cockpit.until("!game.controls.brake")
    cockpit.put(0.1, h=2000.0, V=160.0, power=1.0, **AIR)
    cockpit.hold("ArrowUp", "s.gamma > 0.02")
    cockpit.hold("ArrowDown", "game.controls.pitch < -0.3")
    cockpit.hold("ArrowRight", "s.bank > 0.1")
    cockpit.hold("ArrowLeft", "s.bank < 0")
    cockpit.page.key("c")
    cockpit.until("game.camera === 'cockpit'")
    cockpit.page.key("t")
    cockpit.until("game.warp === 2")
    cockpit.page.key("p")
    cockpit.until("game.paused")
    stopped = cockpit.get("s.t")
    frames = cockpit.get("game.frames")
    cockpit.until(f"game.frames > {frames + 2}")
    assert cockpit.get("s.t") == stopped
    cockpit.page.key("p")
    cockpit.until(f"s.t > {stopped}")
    cockpit.page.key("r")
    cockpit.until("s.on_ground && s.h < 1 && s.t < 5")


def test_the_page_does_not_scroll_while_flying(cockpit):
    where = "Array.from(document.querySelectorAll('*')).reduce((sum, e) => sum + e.scrollTop, 0)"
    before = cockpit.js(where)
    for key in (" ", "ArrowDown", "ArrowDown", "ArrowUp"):
        cockpit.page.key(key)
    time.sleep(0.5)
    assert cockpit.js(where) == before


def test_messages_for_the_limiter_the_stall_an_empty_tank_and_a_crash(cockpit):
    cockpit.put(0.5, h=2500.0, V=284.0, power=1.0, **AIR)
    cockpit.note("the limit of this model")
    cockpit.shot("f2_limiter")
    cockpit.put(0.0, h=2500.0, V=45.0, power=0.0, throttle=0.0, **AIR)
    cockpit.note("Stall")
    cockpit.put(1.0, h=2500.0, V=150.0, fuel=0.2, **AIR)
    cockpit.note("Flameout")
    cockpit.put(20.0, h=60.0, V=120.0, on_ground=False, gamma=-0.4, hold=-0.4, bank=0.0, x=9000.0, y=5000.0)
    cockpit.until("s.crashed && game.cover === 'crashed'")
    cockpit.shot("f2_crash")
    cockpit.start()
    assert cockpit.get("[s.crashed, s.on_ground, s.fuel > 2000]") == [False, True, True]


def test_a_rerun_keeps_the_flight(cockpit):
    cockpit.put(1.0, h=3000.0, V=180.0, power=1.0, **AIR)
    before = cockpit.get("s.t")
    cockpit.js("document.body.focus(); document.activeElement.blur && document.activeElement.blur(); window.focus(); null")
    cockpit.page.key("r")  # outside the flight, r is Streamlit's own "rerun" key
    cockpit.page.settle()
    assert cockpit.get("s.t") >= before
    assert cockpit.get("s.h") > 2000
    # The same flight id with another payload, as when a page's text changes: rebuilt around the same flight.
    cockpit.js(f"(() => {{ const w = {FRAME}; w.__old = w.__flight; w.postMessage({{type: 'streamlit:render',"
               f" args: {{kind: 'flight', payload: {json.dumps(json.dumps(PAYLOAD))}}}}}, '*'); }})()")
    cockpit.page.until(f"(() => {{ const w = {FRAME}; return w && w.__flight !== w.__old; }})()")
    assert cockpit.get("s.t") >= before and cockpit.get("s.h > 2000 && game.started")


def test_choosing_two_engines_starts_a_new_flight(cockpit):
    one = cockpit.get("game.id")
    cockpit.put(1.0, h=3000.0, V=180.0, power=1.0, **AIR)
    cockpit.page.toggle("Two engines")
    cockpit.until(f"game.id !== {json.dumps(one)}", 60)
    assert cockpit.get("[s.on_ground, game.started, game.cover]") == [True, False, "start"]


@pytest.mark.parametrize("level", ["explorer", "engineer"])
def test_the_other_levels_take_off(page, level):
    view = Cockpit(page)
    view.open(level)
    view.start()
    view.js(f"(() => {{ const flight = {HERE}, c = flight.game.controls; c.throttle = 1;"
            " for (let n = 0; n < 400 && flight.state.h < 30; n++) { c.pitch = flight.state.V > 68 ? 0.6 : 0; flight.advance(0.2); } })()")
    assert view.get("!s.on_ground && s.h >= 30 && !s.crashed")
    view.shot(f"f2_{level}_airborne")
    assert page.exceptions() == 0 and page.tools.errors == []


def test_a_phone_gets_touch_controls_and_no_sideways_scroll(page):
    page.tools.call("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=1, mobile=True)
    page.tools.call("Emulation.setTouchEmulationEnabled", enabled=True)
    try:
        view = Cockpit(page)
        view.open("explorer")
        assert "tall lever" in view.js(f"({FRAME}).document.querySelector('.card').innerText")
        view.shot("f2_phone_start")
        view.js(f"({FRAME}).document.querySelector('.go').click()")
        lever = json.loads(view.js(f"(() => {{ const w = {FRAME}, f = w.frameElement.getBoundingClientRect(),"
                                   " b = w.document.querySelector('.lever').getBoundingClientRect();"
                                   " return JSON.stringify([f.left + b.left + b.width / 2, f.top + b.top + 4]); })()"))
        page.tools.call("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": lever[0], "y": lever[1]}])
        page.tools.call("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
        view.until("game.controls.throttle > 0.9")
        view.shot("f2_phone_flying")
        assert view.js("document.documentElement.scrollWidth") <= 390
        assert view.js(f"(() => {{ const d = ({FRAME}).document.documentElement; return d.scrollWidth <= d.clientWidth; }})()")
    finally:
        page.tools.call("Emulation.clearDeviceMetricsOverride")
        page.tools.call("Emulation.setTouchEmulationEnabled", enabled=False)
    assert page.exceptions() == 0 and page.tools.errors == []
