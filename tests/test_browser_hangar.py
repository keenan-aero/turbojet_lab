"""The hangar home screen and the app shell in a real browser (SPEC 18.3 and 18.5).

Skips without Edge or Chrome. Headless 3D is drawn in software, so this checks behavior and
not the frame rate. Set TC_SHOTS to a folder to keep the pictures for review.
"""

import os
import time
from pathlib import Path

import pytest

import browser

WIDE, PHONE = (1440, 900), 390
FRAME = ("Array.from(document.querySelectorAll('iframe')).map((f) => { try { return f.contentWindow; } catch (e) { return null; } })"
         ".find((w) => w && w.__hangar)")
TITLE = "(document.querySelector('h1') || {}).innerText || ''"
PAGES = ("/?level=%s", "/engine_lab?level=%s")


@pytest.fixture(scope="module")
def page():
    with browser.open_app(webgl=True, size=WIDE) as opened:
        yield opened


@pytest.fixture(autouse=True)
def clean(page):
    """Every check leaves no exception and no script error behind."""
    page.tools.errors.clear()
    yield
    page.tools.call("Emulation.clearDeviceMetricsOverride")
    page.tools.call("Emulation.setEmulatedMedia", features=[])
    assert page.exceptions() == 0
    assert page.tools.errors == []


def shot(page, name):
    folder = os.environ.get("TC_SHOTS")
    if folder:
        page.screenshot(str(Path(folder) / f"{name}.png"))


def scene(page, expression):
    """Evaluate an expression with `w`, the hangar's window."""
    return page.tools.js(f"(() => {{ const w = {FRAME}; return w ? ({expression}) : null; }})()")


def open_home(page, level="engineer"):
    page.open(f"/?level={level}")
    page.until(f"(() => {{ const w = {FRAME}; return !!w && w.__hangar.read().live; }})()", timeout=60)
    time.sleep(0.5)


def spot(page, target):
    """Return the page position of the clickable object: below its button, on the object itself."""
    return page.tools.js(
        f"(() => {{ const w = {FRAME}, f = w.frameElement.getBoundingClientRect(),"
        f" b = w.document.querySelector('[data-target={target}]').getBoundingClientRect();"
        " return [f.left + b.left + b.width / 2, f.top + b.top + b.height / 2 + 55]; })()")


@pytest.mark.parametrize("target, title", [("cockpit", "TEST FLIGHT"), ("engine", "ENGINE LAB")])
def test_clicking_an_object_opens_its_page(page, target, title):
    open_home(page)
    page.until(f"(() => {{ const w = {FRAME}; return !w.__hangar.read().looping; }})()", timeout=30)
    x, y = spot(page, target)
    page.mouse("mouseMoved", x, y)
    page.until(f"(() => {{ const w = {FRAME}; return w.__hangar.read().hover === '{target}'; }})()", timeout=15)
    label = scene(page, f"w.getComputedStyle(w.document.querySelector('[data-target={target}] span')).opacity")
    assert label is not None
    shot(page, f"hover_{target}")
    page.mouse("mousePressed", x, y)
    page.mouse("mouseReleased", x, y)
    page.until(f"({TITLE}).toUpperCase() === '{title}'")


@pytest.mark.parametrize("target, title", [("cockpit", "TEST FLIGHT"), ("engine", "ENGINE LAB")])
def test_the_objects_are_buttons_for_the_keyboard(page, target, title):
    open_home(page)
    scene(page, f"w.document.querySelector('[data-target={target}]').focus()")
    page.key("Enter")
    page.until(f"({TITLE}).toUpperCase() === '{title}'")


def test_the_scene_rests_when_nothing_moves(page):
    open_home(page)
    page.mouse("mouseMoved", 5, 5)
    page.until(f"(() => {{ const w = {FRAME}; return !w.__hangar.read().looping; }})()", timeout=30)
    draws = scene(page, "w.__hangar.read().draws")
    time.sleep(1.5)
    assert scene(page, "w.__hangar.read().draws") == draws


def test_the_level_selector_keeps_the_scene_and_changes_its_plate(page):
    open_home(page)
    scene(page, "w.kept = true")
    page.click_text(".st-key-kb_level label", "Explorer")
    page.until(f"(() => {{ const w = {FRAME}; return w && /cars/.test(w.__hangar.read().plate || ''); }})()")
    assert scene(page, "w.kept === true")


def test_without_webgl_the_still_image_keeps_both_buttons(page):
    script = ("HTMLCanvasElement.prototype.getContext = (function (real) { return function (kind) {"
              " return /webgl/.test(kind) ? null : real.apply(this, arguments); }; })(HTMLCanvasElement.prototype.getContext);")
    added = page.tools.call("Page.addScriptToEvaluateOnNewDocument", source=script)
    try:
        page.open("/?level=pilot")
        page.until(f"(() => {{ const w = {FRAME}; return !!w && w.__hangar.read().still; }})()")
        assert scene(page, "w.document.querySelector('.hangar img').naturalWidth") > 600
        assert "picture" in scene(page, "w.document.querySelector('.say').textContent")
        time.sleep(1.5)  # the splash is gone
        shot(page, "still_image")
        scene(page, "w.document.querySelector('[data-target=engine]').click()")
        page.until(f"({TITLE}).toUpperCase() === 'ENGINE LAB'")
    finally:
        page.tools.call("Page.removeScriptToEvaluateOnNewDocument", identifier=added["identifier"])


def test_reduced_motion_is_respected(page):
    page.tools.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
    open_home(page)
    assert page.tools.js("getComputedStyle(document.querySelector('[class*=st-key-kb_page_]')).animationDuration") in ("0.001s", "1ms")
    assert scene(page, "w.__hangar.read().draws") < 12  # no opening camera move


@pytest.mark.parametrize("level", ["explorer", "pilot", "engineer"])
def test_no_page_of_the_new_design_scrolls_sideways_on_a_phone(page, level):
    page.tools.call("Emulation.setDeviceMetricsOverride", width=PHONE, height=844, deviceScaleFactor=1, mobile=True)
    paths = PAGES + (("/free_play?level=%s",) if level == "engineer" else ())
    for path in paths:
        page.open(path % level, ready=f"({TITLE}) !== ''")
        time.sleep(0.5)
        widths = page.tools.js("[document.documentElement.scrollWidth, document.querySelector('[data-testid=\"stMain\"]').scrollWidth]")
        assert max(widths) <= PHONE, (path, widths)
        menu = page.tools.js("(() => { const b = document.querySelector('.st-key-kb_small button'); return b ? b.getBoundingClientRect().height : 0; })()")
        assert menu >= 44, path


def test_the_phone_menu_opens_every_page_and_changes_level(page):
    page.tools.call("Emulation.setDeviceMetricsOverride", width=PHONE, height=844, deviceScaleFactor=1, mobile=True)
    page.open("/?level=engineer", ready=f"({TITLE}) !== ''")
    page.click(".st-key-kb_small button")
    page.until("document.querySelectorAll('[data-testid=\"stPopoverBody\"] a').length >= 10")
    page.until("!!document.querySelector('.st-key-kb_level_engineer button')")
    chosen = page.tools.js("getComputedStyle(document.querySelector('.st-key-kb_level_engineer button')).backgroundColor")
    assert chosen == "rgb(153, 0, 0)"  # cardinal under its white text, also in a menu
    shot(page, "phone_menu")
    page.click_text('[data-testid="stPopoverBody"] button', "Pilot")
    page.until("/level=pilot/.test(location.search)")
    page.until("!document.querySelector('[data-testid=\"stPopoverBody\"]')", timeout=10)  # the menu closes itself


def test_no_streamlit_chrome_is_visible(page):
    open_home(page)
    for part in ("stHeader", "stToolbar", "stDecoration", "stSidebar"):
        box = page.tools.js(f"(() => {{ const e = document.querySelector('[data-testid={part}]'); if (!e) return 0;"
                            " const s = getComputedStyle(e); return s.display === 'none' || s.visibility === 'hidden' ? 0 : e.getBoundingClientRect().height; })()")
        assert box == 0, part
