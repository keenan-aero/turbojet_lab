"""Test Flight missions in a real browser (SPEC 17.8, 17.10): the goal line, the log, the debrief and the speed-up.

A small autopilot in the page moves the same controls a player does, and __flight.advance()
runs the same fixed steps as the frames, so a twenty-minute climb takes a moment.
"""

import json

import pytest

from browser import open_app
from test_browser_flight_page import FRAME, HERE, SIZE, Cockpit

# Holds a speed with the stick (excess thrust over weight sets the climb angle) until the mission ends.
CLIMB = """(() => { const flight = %s, game = flight.game, s = flight.state, c = game.controls;
  for (let n = 0; n < 14000 && !game.over; n++) {
    c.throttle = 1;
    const weight = (9000 + s.fuel) * 9.80665, want = (s.thrust - s.drag) / weight + 0.02 * (s.V - %s);
    c.pitch = s.on_ground ? (s.V > 62 ? 1 : 0) : Math.max(-1, Math.min(1, s.V / 9.8 * (Math.max(want, s.h < 50 ? 0.02 : -0.2) - s.gamma) / 1.5));
    flight.advance(0.1);
  } return game.over; })()"""
# Turns to the waypoint, then holds height and speed.
CRUISE = """(() => { const flight = %s, game = flight.game, s = flight.state, c = game.controls;
  for (let n = 0; n < 14000 && !game.over; n++) {
    const turn = Math.atan2(%s - s.y, %s - s.x) - s.chi, error = Math.atan2(Math.sin(turn), Math.cos(turn));
    c.roll = Math.max(-1, Math.min(1, 3 * (Math.max(-0.5, Math.min(0.5, 1.5 * error)) - s.bank)));
    c.pitch = Math.max(-1, Math.min(1, s.V / 9.8 * (Math.max(-0.1, Math.min(0.1, (8000 - s.h) / (8 * s.V))) - s.gamma) / 1.2));
    c.throttle = Math.max(0, Math.min(1, 0.45 + 0.05 * (%s - s.V)));
    flight.advance(0.1);
  } return game.over; })()"""


@pytest.fixture(scope="module")
def page():
    with open_app(webgl=True, size=SIZE) as opened:
        yield opened


def choose(page, level, title):
    """Open Test Flight and choose a mission."""
    view = Cockpit(page)
    view.open(level)
    page.click_text('[data-testid="stRadio"] label', title)
    view.until("game.cover === 'start' && !!flight.mission", 30)
    page.settle(0.3)
    return view


def debrief(page, text):
    """Wait until the page shows a text of the debrief."""
    page.until(f"document.querySelector('[data-testid=\"stMain\"]').innerText.indexOf({json.dumps(text)}) >= 0", 60)


def goal_line(page, text):
    """Wait until the next frame has drawn the mission's goal line."""
    page.until(f"({FRAME}).document.querySelector('.way').innerText.indexOf({json.dumps(text)}) >= 0", 30)


def clean(page):
    assert page.exceptions() == 0 and page.tools.errors == []


def show_debrief(page, view, name):
    """Scroll to the debrief and take a review screenshot."""
    page.tools.js("Array.from(document.querySelectorAll('h3')).find(h => /Debrief|How did/.test(h.innerText)).scrollIntoView()")
    view.shot(name)


def test_the_climb_to_11_km_ends_with_a_debrief(page):
    view = choose(page, "pilot", "The thin air")
    view.start()
    goal_line(page, "11,000 m to go")
    assert view.js(CLIMB % (HERE, 190))
    view.until("game.cover === 'reached'")
    debrief(page, "Mission complete")
    debrief(page, "because the air is thinner")
    show_debrief(page, view, "f4_debrief_thin_air")
    log = view.get("game.log")
    assert abs(len(log) - view.get("s.t")) < 4  # one row a second, plus the first and the last
    clean(page)


def test_a_fast_cruise_is_told_why_it_burned_more(page):
    from game.flight_missions import WAYPOINT

    view = choose(page, "engineer", "Cruise on the least fuel")
    view.start()
    goal_line(page, "turn right 40")
    view.shot("f4_cruise_start")
    assert view.js(CRUISE % (HERE, WAYPOINT[1], WAYPOINT[0], 240))
    debrief(page, "faster than the best-efficiency speed")
    show_debrief(page, view, "f4_debrief_cruise")
    clean(page)


def test_a_mission_flies_the_same_at_every_time_speed(page):
    view = choose(page, "engineer", "Land on the runway")
    ends = []
    for warp in (1, 8):
        view.start()
        view.js(f"{HERE}.game.warp = {warp}; null")
        view.until("s.t > 8", 60)  # real frames, at that time speed
        ends.append(view.get("game.log[6]"))
        view.js(f"({FRAME}).document.querySelector('[data-act=\"end\"]').click()")
        view.until("game.cover === 'ended'")
        page.settle(0.3)
    assert ends[0] == pytest.approx(ends[1], rel=1e-9)
    clean(page)


def test_explorer_gets_a_simple_debrief_and_the_select_screen_remembers_it(page):
    view = choose(page, "explorer", "Climb high")
    view.start()
    assert view.js(CLIMB % (HERE, 150))
    debrief(page, "You did it!")
    show_debrief(page, view, "f4_debrief_explorer")
    page.click_text('[data-testid="stSidebar"] a, [data-testid="stSidebar"] button', "Missions")
    page.until("document.body.innerText.indexOf('1 of 2 flights done') >= 0", 60)
    page.tools.js("Array.from(document.querySelectorAll('h3')).find(h => /Test Flight/.test(h.innerText)).scrollIntoView()")
    view.shot("f4_select_explorer")
    page.until("Array.from(document.querySelectorAll('[data-testid=\"stMain\"] button')).some(b => b.innerText.indexOf('Fly') >= 0)", 30)
    page.click_text('[data-testid="stMain"] button', "Fly")
    page.until(f"!!({FRAME})", 60)
    clean(page)
