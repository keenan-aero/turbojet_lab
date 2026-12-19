"""Shared driver for the browser checks: the app under `streamlit run`, headless Edge or Chrome over DevTools.

Only the standard library is used (a small websocket client), so no extra package is needed.
open_app() starts the app and one browser page; browser_page() opens a browser page for any site.
Checks skip when no Chromium-based browser is found or TC_SKIP_BROWSER is set. Set TC_BROWSER to a
browser executable to choose one.
"""

import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from contextlib import contextmanager
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
APP = REPO / "app.py"
SERVER_TIMEOUT = 90  # s, for the app to answer its health check
CALL_TIMEOUT = 60  # s, for one DevTools call
IDLE = ("(() => { const s = document.querySelector('[data-testid=\"stStatusWidget\"]');"
        " return !(s && /Running|Stop/.test(s.innerText)); })()")
KEY_CODES = {"ArrowRight": 39, "ArrowLeft": 37, "ArrowUp": 38, "ArrowDown": 40, "PageDown": 34, "PageUp": 33,
             "Tab": 9, "Enter": 13, "Escape": 27, " ": 32}


def find_browser():
    """Return a Chromium-based browser executable, or None."""
    chosen = os.environ.get("TC_BROWSER")
    if chosen:
        return chosen if Path(chosen).exists() else None
    for name in ("msedge", "microsoft-edge", "microsoft-edge-stable", "google-chrome", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    for variable, parts in (("PROGRAMFILES(X86)", ("Microsoft", "Edge", "Application", "msedge.exe")),
                            ("PROGRAMFILES", ("Microsoft", "Edge", "Application", "msedge.exe")),
                            ("PROGRAMFILES", ("Google", "Chrome", "Application", "chrome.exe")),
                            ("LOCALAPPDATA", ("Google", "Chrome", "Application", "chrome.exe"))):
        base = os.environ.get(variable)
        if base and Path(base, *parts).exists():
            return str(Path(base, *parts))
    return None


def free_port():
    """Return a TCP port that is free right now."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_for(url, timeout):
    """Poll a URL until it answers; return its body."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                return response.read()
        except OSError:
            time.sleep(0.25)
    raise RuntimeError(f"no answer from {url}")


class WebSocket:
    """A minimal RFC 6455 client (text frames, client-side masking), enough for DevTools."""

    def __init__(self, url):
        parts = urllib.parse.urlsplit(url)
        self.sock = socket.create_connection((parts.hostname, parts.port), timeout=CALL_TIMEOUT)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        request = (f"GET {parts.path} HTTP/1.1\r\nHost: {parts.hostname}:{parts.port}\r\nUpgrade: websocket\r\n"
                   f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.sock.sendall(request.encode("ascii"))
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("websocket handshake failed")
            response += chunk
        head, self.buffer = response.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise RuntimeError(head.decode("latin-1"))

    def _read(self, count):
        while len(self.buffer) < count:
            chunk = self.sock.recv(1 << 16)
            if not chunk:
                raise RuntimeError("DevTools connection closed")
            self.buffer += chunk
        data, self.buffer = self.buffer[:count], self.buffer[count:]
        return data

    def send(self, text):
        payload = text.encode("utf-8")
        header = bytes([0x81])  # final frame, text
        if len(payload) < 126:
            header += bytes([0x80 | len(payload)])
        elif len(payload) < 1 << 16:
            header += bytes([0x80 | 126]) + struct.pack(">H", len(payload))
        else:
            header += bytes([0x80 | 127]) + struct.pack(">Q", len(payload))
        mask = os.urandom(4)
        self.sock.sendall(header + mask + bytes(byte ^ mask[i % 4] for i, byte in enumerate(payload)))

    def receive(self):
        message = b""
        while True:
            first, second = self._read(2)
            length = second & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._read(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._read(8))[0]
            data = self._read(length)
            opcode = first & 0x0F
            if opcode == 0x8:
                raise RuntimeError("DevTools connection closed")
            if opcode in (0x9, 0xA):  # ping / pong: not used by DevTools
                continue
            message += data
            if first & 0x80:
                return message.decode("utf-8")

    def close(self):
        self.sock.close()


class DevTools:
    """A minimal synchronous DevTools-protocol client for one page."""

    def __init__(self, websocket_url):
        self.connection = WebSocket(websocket_url)
        self.counter = 0
        self.errors = []

    def call(self, method, **params):
        self.counter += 1
        number = self.counter
        self.connection.send(json.dumps({"id": number, "method": method, "params": params}))
        while True:
            message = json.loads(self.connection.receive())
            if message.get("method") == "Runtime.exceptionThrown":
                details = message["params"]["exceptionDetails"]
                self.errors.append(str(details.get("exception", {}).get("description") or details.get("text"))[:300])
            elif message.get("method") == "Runtime.consoleAPICalled" and message["params"]["type"] == "error":
                self.errors.append(str([arg.get("value", arg.get("description")) for arg in message["params"]["args"]])[:300])
            if message.get("id") == number:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error']}")
                return message.get("result", {})

    def js(self, expression):
        result = self.call("Runtime.evaluate", expression=expression, returnByValue=True)
        if "exceptionDetails" in result:
            raise RuntimeError(f"page script failed: {result['exceptionDetails'].get('text')} in {expression[:120]}")
        return result["result"].get("value")

    def close(self):
        self.connection.close()


class Page:
    """One browser page, with the steps every scenario uses."""

    def __init__(self, tools, base):
        self.tools = tools
        self.base = base

    def settle(self, extra=0.8):
        time.sleep(0.4)
        deadline = time.time() + 60
        while time.time() < deadline and not self.tools.js(IDLE):
            time.sleep(0.15)
        time.sleep(extra)

    def click(self, selector):
        assert self.tools.js(f"(() => {{ const e = document.querySelector({json.dumps(selector)}); if (!e) return false; e.click(); return true; }})()"), selector

    def click_text(self, selector, text):
        script = ("(() => { const e = Array.from(document.querySelectorAll(%s)).find(x => x.innerText.trim().indexOf(%s) >= 0);"
                  " if (!e) return false; e.click(); return true; })()") % (json.dumps(selector), json.dumps(text))
        assert self.tools.js(script), (selector, text)

    def go(self, title):
        """Open a page from the top bar, looking under More if it is not in the bar itself."""
        here = ".st-key-kb_wide [data-testid=\"stPageLink-NavLink\"]"
        if not self.tools.js(f"Array.from(document.querySelectorAll({json.dumps(here)})).some(a => a.innerText.indexOf({json.dumps(title)}) >= 0)"):
            self.click(".st-key-kb_wide [data-testid=\"stPopover\"] button")
            here = "[data-testid=\"stPopoverBody\"] a"
            self.until(f"document.querySelectorAll({json.dumps(here)}).length > 0")
        self.click_text(here, title)

    def toggle(self, text):
        """Flip the toggle or checkbox whose label contains `text` (through its input)."""
        script = ("(() => { const l = Array.from(document.querySelectorAll('label')).find(x => x.innerText.indexOf(%s) >= 0);"
                  " const i = l && l.querySelector('input'); if (!i) return false; i.click(); return true; })()") % json.dumps(text)
        assert self.tools.js(script), text

    def press(self, label, key, times=1, gap=0.0):
        """Focus the slider whose label contains `label` and press a key."""
        focus = ("(() => { const s = Array.from(document.querySelectorAll('[data-testid=\"stSlider\"]'))"
                 ".find(e => e.innerText.indexOf(%s) >= 0); if (!s) return false;"
                 " const h = s.querySelector('input[type=\"range\"]') || s.querySelector('[role=\"slider\"]');"
                 " h.focus(); return true; })()") % json.dumps(label)
        assert self.tools.js(focus), label
        for count in range(times):
            for kind in ("keyDown", "keyUp"):
                self.tools.call("Input.dispatchKeyEvent", type=kind, key=key, code=key, windowsVirtualKeyCode=KEY_CODES[key])
            if gap and count < times - 1:
                time.sleep(gap)

    def exceptions(self):
        return self.tools.js("document.querySelectorAll('[data-testid=\"stException\"]').length")

    def open(self, path, ready=None, timeout=60):
        """Go to a path of the app; wait for the script `ready` to be true, then for Streamlit to settle."""
        self.tools.call("Page.navigate", url=self.base + path)
        if ready:
            self.until(ready, timeout)
        self.settle()

    def until(self, script, timeout=30):
        """Wait until a page script returns a true value; return that value."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            value = self.tools.js(script)
            if value:
                return value
            time.sleep(0.15)
        raise AssertionError(f"never true: {script[:200]}")

    def key(self, key, kinds=("keyDown", "keyUp")):
        """Send one key to whatever has the focus."""
        for kind in kinds:
            extra = {"text": "\r"} if key == "Enter" and kind == "keyDown" else {}
            code = KEY_CODES.get(key, ord(key[0].upper()))
            self.tools.call("Input.dispatchKeyEvent", type=kind, key=key, windowsVirtualKeyCode=code,
                            code=key if len(key) > 1 else "Key" + key.upper(), **extra)

    def mouse(self, kind, x, y, button="left"):
        """Send one mouse event at page coordinates."""
        self.tools.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button=button, clickCount=1,
                        buttons=0 if kind == "mouseReleased" else 1)

    def screenshot(self, path):
        """Save the visible page as a PNG."""
        data = self.tools.call("Page.captureScreenshot", format="png")["data"]
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(data))


def require_browser():
    """Return the browser executable, or skip the test."""
    if os.environ.get("TC_SKIP_BROWSER"):
        pytest.skip("TC_SKIP_BROWSER is set")
    browser = find_browser()
    if not browser:
        pytest.skip("no Chromium-based browser found (set TC_BROWSER)")
    return browser


@contextmanager
def browser_page(base, webgl=False, size=(1500, 2400)):
    """Open one headless browser page and yield a Page for the site at `base`."""
    browser = require_browser()
    debug_port = free_port()
    graphics = ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"] if webgl else ["--disable-gpu"]
    window = None
    tools = None
    with tempfile.TemporaryDirectory(prefix="tc-browser-", ignore_cleanup_errors=True) as profile:
        try:
            window = subprocess.Popen([browser, "--headless=new", *graphics, "--no-first-run", f"--user-data-dir={profile}",
                                       f"--remote-debugging-port={debug_port}", f"--window-size={size[0]},{size[1]}",
                                       "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            targets = json.loads(wait_for(f"http://127.0.0.1:{debug_port}/json", SERVER_TIMEOUT))
            page = next(target for target in targets if target["type"] == "page")
            tools = DevTools(page["webSocketDebuggerUrl"])
            tools.call("Page.enable")
            tools.call("Runtime.enable")
            yield Page(tools, base)
        finally:
            if tools:
                tools.close()
            if window:
                window.terminate()
                window.wait(timeout=30)


@contextmanager
def app_server():
    """Run the app with `streamlit run` and yield its base URL."""
    port = free_port()
    server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(APP), "--server.port", str(port),
                               "--server.headless", "true", "--browser.gatherUsageStats", "false"],
                              cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_for(f"http://127.0.0.1:{port}/_stcore/health", SERVER_TIMEOUT)
        yield f"http://127.0.0.1:{port}"
    finally:
        server.terminate()
        server.wait(timeout=30)


@contextmanager
def open_app(webgl=False, size=(1500, 2400)):
    """Run the app and one browser page; yield the Page."""
    require_browser()
    with app_server() as base, browser_page(base, webgl, size) as page:
        yield page
