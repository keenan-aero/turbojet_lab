"""Browser checks of Build the Engine (SPEC 17.2): the shape sorter and the level 2 connector spots.

Real mouse, touch, tap and keyboard input in headless Edge or Chrome (tests/browser.py): a part
on the wrong spot goes back with a nudge and is never a try; the matching spot takes it; the
engine starts by itself with the fifth part; level 2 has one fuel spot and one shaft spot.
"""

import json
import os
import time

import pytest

from browser import open_app
from game.build_engine import MAIN_PARTS

FRAME = ("Array.from(document.querySelectorAll('iframe')).map(f => f.contentWindow)"
         ".find(x => { try { return x && x.__slots; } catch (e) { return false; } })")
GLIDE = 0.5  # s, longer than the glide back
SHOTS = os.environ.get("TC_SHOTS")  # folder for review screenshots, or unset


@pytest.fixture(scope="module")
def board():
    with open_app(size=(1300, 1400)) as page:
        page.open("/explorer_missions?level=explorer",
                  ready="!!document.querySelector('.st-key-explorer_start_build_engine button')")
        page.click(".st-key-explorer_start_build_engine button")
        page.until(f"!!({FRAME})")
        page.settle()
        yield page


def state(page):
    return page.tools.js(f"(() => {{ const s = {FRAME}.__slots; return JSON.parse(JSON.stringify(s)); }})()")


def status(page):
    return page.tools.js(f"{FRAME}.document.querySelector('.status').textContent")


def center(page, selector):
    """Return the page coordinates of an element in the board's frame, scrolled into view."""
    script = """(() => { const w = %s; const e = w.document.querySelector(%s); if (!e) return null;
      w.frameElement.scrollIntoView({block: 'center'});
      const f = w.frameElement.getBoundingClientRect(), r = e.getBoundingClientRect();
      return [f.left + r.left + r.width / 2, f.top + r.top + r.height / 2]; })()"""
    point = page.tools.js(script % (FRAME, json.dumps(selector)))
    assert point, selector
    return point


def drag(page, piece, spot):
    start, end = center(page, f'[data-piece="{piece}"]'), center(page, f'[data-slot="{spot}"]')
    page.mouse("mousePressed", *start)
    for share in (0.2, 0.6, 1.0):
        page.mouse("mouseMoved", *(a + share * (b - a) for a, b in zip(start, end)))
    page.mouse("mouseReleased", *end)
    time.sleep(GLIDE)


def touch_drag(page, piece, spot):
    start, end = center(page, f'[data-piece="{piece}"]'), center(page, f'[data-slot="{spot}"]')
    send = page.tools.call
    send("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": start[0], "y": start[1]}])
    for share in (0.2, 0.6, 1.0):
        send("Input.dispatchTouchEvent", type="touchMove",
             touchPoints=[{"x": a + share * (b - a), "y": c + share * (d - c)} for a, b, c, d in
                          [(start[0], end[0], start[1], end[1])]])
    send("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
    time.sleep(GLIDE)


def tap(page, selector):
    point = center(page, selector)
    page.mouse("mousePressed", *point)
    page.mouse("mouseReleased", *point)
    time.sleep(0.1)


def test_a_part_bounces_off_every_wrong_spot(board):
    for count, spot in enumerate(("row1", "row2", "row3", "row4"), 1):
        drag(board, "inlet", spot)
        assert state(board)["placed"] == {} and state(board)["nudges"] == count
        assert "doesn't fit here" in status(board)
    assert board.tools.js(f"{FRAME}.document.querySelectorAll('.ghost, .dragging, .bad').length") == 0
    if SHOTS:
        board.screenshot(f"{SHOTS}/f0_level1_nudge.png")


def test_drag_touch_tap_and_keyboard_all_place_a_part(board):
    drag(board, "inlet", "row0")
    touch_drag(board, "compressor", "row1")
    assert state(board)["placed"] == {"row0": "inlet", "row1": "compressor"}
    tap(board, '[data-piece="turbine"]')
    targets = f"Array.from({FRAME}.document.querySelectorAll('.slot.target')).map(e => e.dataset.slot)"
    assert board.tools.js(targets) == ["row3"]  # only the matching spot lights up
    tap(board, '[data-slot="row4"]')
    assert "row4" not in state(board)["placed"] and state(board)["selected"] == "turbine"  # still in hand
    tap(board, '[data-slot="row3"]')
    assert state(board)["placed"]["row3"] == "turbine"
    if SHOTS:
        board.screenshot(f"{SHOTS}/f0_level1_partly_built.png")
    board.tools.js(f"{FRAME}.document.querySelector('[data-piece=\"combustor\"]').focus()")
    board.key("Enter")  # pick it up; the focus moves to its spot
    board.key("Enter")
    time.sleep(0.2)
    assert state(board)["placed"]["row2"] == "combustor"


def test_the_engine_starts_by_itself_with_the_fifth_part(board):
    assert board.tools.js(f"!{FRAME}.document.querySelector('.action.primary')")  # no Test Run button
    drag(board, "nozzle", "row4")
    board.until("document.body.innerText.indexOf('It works!') >= 0")
    board.settle()
    assert board.tools.js(f"!!{FRAME}.document.querySelector('.engine.lit')")
    assert state(board)["placed"] == {f"row{k}": part for k, part in enumerate(MAIN_PARTS)}
    if SHOTS:
        board.screenshot(f"{SHOTS}/f0_level1_running.png")


def test_level_2_has_one_spot_for_each_connector(board):
    board.click(".st-key-build_level_2 button")
    board.until(f"{FRAME}.document.querySelectorAll('[data-slot]').length === 7")
    board.settle()
    boxes = {spot: center(board, f'[data-slot="{spot}"]') for spot in ("port2", "row1", "row2", "row3", "axis")}
    assert abs(boxes["port2"][0] - boxes["row2"][0]) < 3  # right above the Fire Room's spot
    assert boxes["port2"][1] < boxes["row2"][1] < boxes["axis"][1]
    assert abs(boxes["axis"][0] - (boxes["row1"][0] + boxes["row3"][0]) / 2) < 3  # Squeezer to Pinwheel
    drag(board, "fuel_line", "axis")
    drag(board, "shaft", "row0")
    drag(board, "turbine", "port2")
    assert state(board)["placed"] == {} and "doesn't fit here" in status(board)
    drag(board, "fuel_line", "port2")
    drag(board, "shaft", "axis")
    for k, part in enumerate(MAIN_PARTS):
        drag(board, part, f"row{k}")
    if SHOTS:
        board.screenshot(f"{SHOTS}/f0_level2_built.png")
    tap(board, ".action.primary")
    board.until("document.body.innerText.indexOf('It works!') >= 0")


def test_level_3_still_has_five_fuel_spots(board):
    board.click(".st-key-build_level_3 button")
    board.until(f"{FRAME}.document.querySelectorAll('[data-slot]').length === 11")
    board.settle()
    drag(board, "inlet", "port0")
    assert state(board)["placed"] == {"port0": "inlet"}  # nothing is refused
    if SHOTS:
        board.screenshot(f"{SHOTS}/f0_level3.png")


def test_phone_width_has_no_sideways_scroll(board):
    board.tools.call("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=2, mobile=True)
    try:
        board.click(".st-key-build_level_1 button")
        board.until(f"{FRAME}.document.querySelectorAll('[data-slot]').length === 5")
        board.settle()
        center(board, ".engine")
        assert board.tools.js("document.documentElement.scrollWidth <= 391")
        assert board.tools.js(f"{FRAME}.document.documentElement.scrollWidth <= {FRAME}.innerWidth + 1")
        if SHOTS:
            board.screenshot(f"{SHOTS}/f0_level1_phone.png")
    finally:
        board.tools.call("Emulation.clearDeviceMetricsOverride")


def test_no_exceptions_and_no_script_errors(board):
    assert board.exceptions() == 0
    assert board.tools.errors == []
