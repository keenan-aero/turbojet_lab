"""Every page of every level in a real browser, on a wide screen and on a phone (SPEC 18.3, 18.8).

Each page must open without an exception or a script error, with its title, and without
sideways scrolling. Skips without Edge or Chrome.
"""

import time

import pytest

import browser
from ui import levels

SIZES = {"wide": (1440, 900), "phone": (390, 844)}
TITLE = "(document.querySelector('h1') || {}).innerText || ''"
BUSY = "document.querySelector('.stApp').getAttribute('data-test-script-state') === 'running'"
WIDTHS = "[document.documentElement.scrollWidth, document.querySelector('[data-testid=\"stMain\"]').scrollWidth]"


@pytest.fixture(scope="module")
def page():
    with browser.open_app(webgl=True, size=SIZES["wide"]) as opened:
        yield opened


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
@pytest.mark.parametrize("size", list(SIZES))
def test_every_page_opens_cleanly_and_fits(page, level, size):
    width, height = SIZES[size]
    page.tools.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=size == "phone")
    for key in levels.LEVEL_PAGES[level]:
        path = "/" if key == "home" else "/" + levels.PAGES[key].path.split("/")[-1].removesuffix(".py")
        page.open(f"{path}?level={level}", ready=f"({TITLE}) !== '' && !({BUSY})")
        time.sleep(0.4)  # the browser components mount
        assert page.exceptions() == 0, (level, key)
        assert page.tools.errors == [], (level, key)
        widths = page.tools.js(WIDTHS)
        assert max(widths) <= width, (level, key, widths)
