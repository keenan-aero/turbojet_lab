"""Save the hangar's still image, ui/frontend/brand/hangar.jpg (SPEC 18.5). Offline; not used by the app.

The home screen shows this picture while the 3D scene loads, and keeps it when the browser has
no WebGL. Run it again after changing the scene (it needs Edge or Chrome):

    python tools/make_hangar_still.py
"""

import base64
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tests"))

import browser  # noqa: E402  (the headless browser driver of the tests)

TARGET = REPO / "ui" / "frontend" / "brand" / "hangar.jpg"
SCENE = ("Array.from(document.querySelectorAll('iframe')).map((f) => f.contentWindow)"
         ".find((w) => w.__hangar && w.__hangar.read().live)")


def main():
    """Open the Engineer home screen, take the scene's picture and save it."""
    with browser.open_app(webgl=True, size=(1440, 900)) as page:
        page.open("/?level=engineer")
        page.until(f"!!({SCENE})", timeout=60)
        picture = page.tools.js(f"({SCENE}).__hangar.snapshot()")
    TARGET.write_bytes(base64.b64decode(picture.split(",", 1)[1]))
    print(f"wrote {TARGET} ({TARGET.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
