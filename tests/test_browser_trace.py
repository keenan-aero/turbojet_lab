"""Browser checks of the point-to-point T-s and P-v drawing (SPEC 16.5; final round, Rev 21).

The app runs under `streamlit run` and is driven in headless Edge or Chrome over the
DevTools protocol, through the small standard-library websocket client below (no extra
package). A sampler inside the engine frame copies window.__charts every 30 ms. For every drawing
("run") a scenario starts, the checks are:
  - progress rises steadily from 0 to 1 (a run cut short by a newer change only rises);
  - the drawn path length only increases, on T-s, P-v and the through-the-engine lanes;
  - the axes do not change during the drawing;
  - no frame shows the complete new cycle before progress reaches 1.
Scenarios: a single change, rapid changes, a change mid-drawing, a change during a
spool-up, a rerun with the same cycle, a page switch and back, a level switch, Replay
drawing, and reduced motion with the "Animate drawing" toggle.

Skipped when no Chromium-based browser is found or TC_SKIP_BROWSER is set. Set
TC_BROWSER to a browser executable to choose one.
"""

import base64
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
APP = REPO / "app.py"
SERVER_TIMEOUT = 90  # s, for the app to answer its health check
CALL_TIMEOUT = 60  # s, for one DevTools call
SAMPLE_MS = 30  # ms between sampler copies
DEBOUNCE_MS = 250  # ms, a drawing starts no sooner than this after the newest target arrives
FIRST_PROGRESS_MAX = 0.3  # -, a drawing seen from its start begins near 0
STEP_MAX = 0.25  # -, largest progress jump between two samples ("steadily")
LENGTH_SLACK = 0.5  # px, round-off allowed in drawn lengths
NEARLY_DONE = 0.98  # -, beyond this the unfinished part may be under a pixel; the last state still waits for 1
CHARTS = ("ts", "pv", "along")
STATIONS = 6

FRAME = ("Array.from(document.querySelectorAll('iframe')).map(f => f.contentWindow)"
         ".find(x => { try { return x && x.__charts && x.__engine; } catch (e) { return false; } })")
SAMPLER = """(() => {
  const w = %s;
  if (!w) return false;
  if (!w.__tclog) {
    w.__tclog = [];
    w.setInterval(() => {
      const c = w.__charts || {}, e = w.__engine || {};
      if (!c.trace) return;
      w.__tclog.push(JSON.parse(JSON.stringify({ at: w.performance.now(), mount: w.TC_MOUNT, trace: c.trace,
                                                 t: e.t, readout: e.readout })));
    }, %d);
  }
  w.__tclog.length = 0;
  return true;
})()""" % (FRAME, SAMPLE_MS)
IDLE = ("(() => { const s = document.querySelector('[data-testid=\"stStatusWidget\"]');"
        " return !(s && /Running|Stop/.test(s.innerText)); })()")
KEY_CODES = {"ArrowRight": 39, "ArrowLeft": 37, "PageDown": 34, "PageUp": 33}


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


class Bench:
    """The running app in one browser page, with the scenario steps."""

    def __init__(self, tools, base):
        self.tools = tools
        self.base = base

    def settle(self, extra=0.8):
        time.sleep(0.4)
        deadline = time.time() + 60
        while time.time() < deadline and not self.tools.js(IDLE):
            time.sleep(0.15)
        time.sleep(extra)

    def goto(self, path):
        self.tools.call("Page.navigate", url=self.base + path)
        self.wait_for_engine()

    def wait_for_engine(self):
        deadline = time.time() + 60
        while time.time() < deadline:
            if self.tools.js(f"!!({FRAME})"):
                break
            time.sleep(0.2)
        self.settle()

    def click(self, selector):
        assert self.tools.js(f"(() => {{ const e = document.querySelector({json.dumps(selector)}); if (!e) return false; e.click(); return true; }})()"), selector

    def click_text(self, selector, text):
        script = ("(() => { const e = Array.from(document.querySelectorAll(%s)).find(x => x.innerText.trim().indexOf(%s) >= 0);"
                  " if (!e) return false; e.click(); return true; })()") % (json.dumps(selector), json.dumps(text))
        assert self.tools.js(script), (selector, text)

    def toggle(self, text):
        """Flip the toggle or checkbox whose label contains `text` (through its input)."""
        script = ("(() => { const l = Array.from(document.querySelectorAll('label')).find(x => x.innerText.indexOf(%s) >= 0);"
                  " const i = l && l.querySelector('input'); if (!i) return false; i.click(); return true; })()") % json.dumps(text)
        assert self.tools.js(script), text

    def frame_click(self, selector):
        assert self.tools.js(f"(() => {{ const w = {FRAME}; const b = w && w.document.querySelector({json.dumps(selector)});"
                             " if (!b) return false; b.click(); return true; })()"), selector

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

    def trace(self):
        return self.tools.js(f"(() => {{ const w = {FRAME}; return w && w.__charts.trace ? JSON.parse(JSON.stringify(w.__charts.trace)) : null; }})()")

    def record(self, action, seconds):
        """Install the sampler, run the action, wait, and return the frames recorded."""
        assert self.tools.js(SAMPLER), "no engine frame"
        action()
        time.sleep(seconds)
        frames = self.tools.js(f"(() => {{ const w = {FRAME}; return w ? w.__tclog.splice(0) : null; }})()")
        assert frames, "no frames recorded"
        return frames

    def exceptions(self):
        return self.tools.js("document.querySelectorAll('[data-testid=\"stException\"]').length")


@pytest.fixture(scope="module")
def bench(tmp_path_factory):
    if os.environ.get("TC_SKIP_BROWSER"):
        pytest.skip("TC_SKIP_BROWSER is set")
    browser = find_browser()
    if not browser:
        pytest.skip("no Chromium-based browser found (set TC_BROWSER)")
    port, debug_port = free_port(), free_port()
    server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(APP), "--server.port", str(port),
                               "--server.headless", "true", "--browser.gatherUsageStats", "false"],
                              cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    profile = tmp_path_factory.mktemp("browser-profile")
    window = None
    tools = None
    try:
        wait_for(f"http://127.0.0.1:{port}/_stcore/health", SERVER_TIMEOUT)
        window = subprocess.Popen([browser, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
                                   f"--remote-debugging-port={debug_port}", "--window-size=1500,2400", "about:blank"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        targets = json.loads(wait_for(f"http://127.0.0.1:{debug_port}/json", SERVER_TIMEOUT))
        page = next(target for target in targets if target["type"] == "page")
        tools = DevTools(page["webSocketDebuggerUrl"])
        tools.call("Page.enable")
        tools.call("Runtime.enable")
        app = Bench(tools, f"http://127.0.0.1:{port}")
        app.goto("/free_play?level=engineer")
        app.click(".st-key-btn_start button")
        app.settle(3.5)  # the first drawing finishes
        yield app
    finally:
        if tools:
            tools.close()
        if window:
            window.terminate()
        server.terminate()
        server.wait(timeout=30)


# --- Checks on the recorded frames -------------------------------------------------------------------------------


def runs_started(frames, after):
    """Return the run numbers (drawings) started during the recording, in order."""
    return sorted({frame["trace"]["run"] for frame in frames if frame["trace"]["run"] > after})


def check_run(frames, run, must_finish):
    """Assert the four drawing rules for one run; return its frames."""
    mine = [frame for frame in frames if frame["trace"]["run"] == run]
    assert mine, f"run {run} not recorded"
    progress = [frame["trace"]["progress"] for frame in mine]
    assert progress[0] <= FIRST_PROGRESS_MAX, f"run {run} first seen at progress {progress[0]}"
    assert all(b >= a - 1e-9 for a, b in zip(progress, progress[1:])), f"run {run}: progress went back"
    assert all(b - a <= STEP_MAX for a, b in zip(progress, progress[1:])), f"run {run}: progress jumped"
    if must_finish:
        assert progress[-1] == 1, f"run {run} did not finish ({progress[-1]})"
    axes = {frame["trace"]["axes"] for frame in mine}
    assert len(axes) == 1 and None not in axes, f"run {run}: axes changed during the drawing"
    for chart in CHARTS:
        drawn = [frame["trace"]["draw"][chart] for frame in mine
                 if chart in frame["trace"]["draw"] and frame["trace"]["draw"][chart].get("run") == run]
        if not drawn:
            continue
        lengths = [item["drawn"] for item in drawn]
        assert all(b >= a - LENGTH_SLACK for a, b in zip(lengths, lengths[1:])), f"run {run} {chart}: drawn length shrank"
        for item in drawn:
            if item["progress"] < 1:
                assert item["markers"] < STATIONS, f"run {run} {chart}: every state shown at {item['progress']}"
            if item["progress"] < NEARLY_DONE:
                assert item["drawn"] < item["total"] - LENGTH_SLACK, f"run {run} {chart}: whole cycle shown at {item['progress']}"
            if item["progress"] >= 1:
                assert item["drawn"] == pytest.approx(item["total"], abs=1.0) and item["markers"] == STATIONS, (chart, item)
    return mine


def check_runs(frames, runs, last_must_finish=True):
    for run in runs:
        check_run(frames, run, must_finish=last_must_finish and run == runs[-1])


def check_debounce(frames, runs):
    """Every drawing a change starts waits at least DEBOUNCE_MS after the newest target arrived.

    The browser measures the wait itself (state.trace.waited, from the arrival of the newest
    target to the pen start), because the sampler's timer can run late under load. A payload
    that repeats the waiting target does not restart the wait.
    """
    for run in runs:
        waited = next(frame["trace"]["waited"] for frame in frames if frame["trace"]["run"] == run)
        assert waited is not None and waited >= DEBOUNCE_MS, f"run {run} started {waited} ms after its target arrived"


def check_untouched(frames, before):
    """No drawing restarted: same cycle, same axes, progress 1 throughout."""
    for frame in frames:
        trace = frame["trace"]
        assert trace["progress"] == 1 and trace["phase"] == "done", trace["phase"]
        assert trace["sig"] == before["sig"] and trace["axes"] == before["axes"]


def readout_times(frame):
    match = re.search(r"t = ([0-9.]+) / ([0-9.]+) s", frame.get("readout") or "")
    return (float(match.group(1)), float(match.group(2))) if match else None


# --- Scenarios (in order; they share one browser page) -----------------------------------------------------------


def test_single_change_is_drawn_point_to_point(bench):
    before = bench.trace()
    assert before["phase"] == "done" and before["progress"] == 1
    frames = bench.record(lambda: bench.press("pressure ratio", "ArrowRight"), 4.5)
    runs = runs_started(frames, before["run"])
    assert len(runs) == 1
    check_runs(frames, runs)
    check_debounce(frames, runs)
    assert frames[-1]["trace"]["ghost"]  # the previous cycle stays as a ghost


def test_rapid_changes_draw_once_for_the_final_value(bench):
    before = bench.trace()
    frames = bench.record(lambda: bench.press("Throttle", "ArrowLeft", times=6, gap=0.17), 5.5)
    runs = runs_started(frames, before["run"])
    assert runs, "no drawing after the changes"
    check_runs(frames, runs)
    check_debounce(frames, runs)
    final = frames[-1]["trace"]
    assert final["phase"] == "done" and final["sig"] != before["sig"]


def test_a_change_mid_drawing_restarts_cleanly(bench):
    before = bench.trace()

    def two_changes():
        bench.press("pressure ratio", "ArrowRight")
        time.sleep(1.0)
        bench.press("pressure ratio", "ArrowRight")

    frames = bench.record(two_changes, 5.0)
    runs = runs_started(frames, before["run"])
    assert len(runs) >= 2
    first = check_run(frames, runs[0], must_finish=False)
    assert first[-1]["trace"]["progress"] < 1  # cut short by the newer change
    check_runs(frames, runs[1:])
    check_debounce(frames, runs)


def test_a_spool_up_draws_the_target_once_with_moving_dots(bench):
    before = bench.trace()
    frames = bench.record(lambda: bench.press("Throttle", "PageDown"), 5.0)
    runs = runs_started(frames, before["run"])
    assert len(runs) == 1  # playback states never start a new drawing
    mine = check_run(frames, runs[0], must_finish=True)
    spooling = [frame for frame in mine if frame["trace"]["progress"] < 1 and readout_times(frame)
                and readout_times(frame)[0] < readout_times(frame)[1]]
    assert spooling, "the drawing did not overlap the spool-up"


def test_a_rerun_with_the_same_cycle_leaves_the_drawing_alone(bench):
    before = bench.trace()
    assert before["phase"] == "done"

    def toggle_twice():
        bench.toggle("Exploded view")
        bench.settle(0.3)
        bench.toggle("Exploded view")

    frames = bench.record(toggle_twice, 2.0)
    assert len({frame["mount"] for frame in frames}) >= 2  # the payload was mounted again
    check_untouched(frames, before)


def test_a_page_switch_and_back_keeps_the_drawing(bench):
    before = bench.trace()
    bench.click_text("[data-testid=\"stSidebar\"] a", "Theory")
    bench.settle(1.0)
    bench.click_text("[data-testid=\"stSidebar\"] a", "Free Play")
    bench.wait_for_engine()
    frames = bench.record(lambda: None, 2.0)
    check_untouched(frames, before)
    assert frames[-1]["trace"]["run"] == 0  # a new frame, and nothing was redrawn


def test_a_level_switch_keeps_or_cleanly_draws_the_cycle(bench):
    before = bench.trace()
    bench.click_text("[data-testid=\"stRadio\"] label", "Pilot")
    bench.wait_for_engine()
    frames = bench.record(lambda: None, 3.5)
    if frames[0]["trace"]["sig"] == before["sig"]:
        check_untouched(frames, before)  # the same cycle on Fly the Engine: kept as drawn
    else:
        check_runs(frames, runs_started(frames, 0))
    bench.click_text("[data-testid=\"stRadio\"] label", "Engineer")
    bench.wait_for_engine()
    assert bench.trace()["sig"] == before["sig"]


def test_replay_draws_again_inside_the_same_axes(bench):
    before = bench.trace()
    frames = bench.record(lambda: bench.frame_click("[data-trace=\"replay\"]"), 3.5)
    runs = runs_started(frames, before["run"])
    assert len(runs) == 1
    check_runs(frames, runs)
    assert {frame["trace"]["axes"] for frame in frames} == {before["axes"]}
    assert frames[-1]["trace"]["ghost"] == before["ghost"]


def test_reduced_motion_draws_at_once_unless_animate_drawing_is_on(bench):
    bench.tools.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
    try:
        bench.goto("/free_play?level=engineer")  # a reload is a new Streamlit session: start the engine again
        bench.click(".st-key-btn_start button")
        bench.settle(1.5)
        state = bench.trace()
        assert state["reduced"] and not state["animate"]
        before = bench.trace()
        frames = bench.record(lambda: bench.press("pressure ratio", "ArrowLeft"), 2.0)
        runs = runs_started(frames, before["run"])
        assert len(runs) == 1, (before, frames[0]["trace"], frames[-1]["trace"], {frame["mount"] for frame in frames})
        mine = [frame for frame in frames if frame["trace"]["run"] == runs[0]]
        assert all(frame["trace"]["progress"] == 1 for frame in mine)  # drawn at once
        assert {frame["trace"]["axes"] for frame in mine} == {mine[0]["trace"]["axes"]}

        bench.frame_click("[data-trace=\"animate\"]")
        time.sleep(0.3)  # the state is published on the next animation frame
        assert bench.trace()["animate"]
        assert bench.tools.js(FRAME + ".document.querySelector('[data-trace=animate]').getAttribute('aria-pressed')") == "true"
        before = bench.trace()
        frames = bench.record(lambda: bench.press("pressure ratio", "ArrowLeft"), 4.0)
        runs = runs_started(frames, before["run"])
        assert len(runs) == 1
        check_runs(frames, runs)  # the pen draws again, overriding the setting
        bench.frame_click("[data-trace=\"animate\"]")
        time.sleep(0.3)
        assert not bench.trace()["animate"]
    finally:
        bench.tools.call("Emulation.setEmulatedMedia", features=[])


def test_no_exceptions_and_no_script_errors(bench):
    assert bench.exceptions() == 0
    assert bench.tools.errors == []
