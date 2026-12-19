"""Browser checks of the point-to-point T-s and P-v drawing (SPEC 16.5; final round, Rev 21).

The app runs under `streamlit run` and is driven in headless Edge or Chrome over the
DevTools protocol (tests/browser.py). A sampler inside the engine frame copies
window.__charts every 30 ms. For every drawing ("run") a scenario starts, the checks are:
  - progress rises steadily from 0 to 1 (a run cut short by a newer change only rises);
  - the drawn path length only increases, on T-s, P-v and the through-the-engine lanes;
  - the axes do not change during the drawing;
  - no frame shows the complete new cycle before progress reaches 1.
Scenarios: a single change, rapid changes, a change mid-drawing, a change during a
spool-up, a rerun with the same cycle, a page switch and back, a level switch, Replay
drawing, and reduced motion with the "Animate drawing" toggle.
"""

import json
import re
import time

import pytest

from browser import IDLE, Page, open_app

SAMPLE_MS = 30  # ms between sampler copies
DEBOUNCE_MS = 250  # ms, a drawing starts no sooner than this after the newest target arrives
FIRST_PROGRESS_MAX = 0.3  # -, a drawing seen from its start begins near 0
STEP_MAX = 0.25  # -, largest progress jump between two samples ("steadily")
LENGTH_SLACK = 0.5  # px, round-off allowed in drawn lengths
NEARLY_DONE = 0.98  # -, beyond this the unfinished part may be under a pixel; the last state still waits for 1
FINISH_TIMEOUT = 15  # s, extra time for a drawing to finish on a slow machine
STEADY_LOOKS = 5  # looks in a row (0.2 s apart) that must find the engine frame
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


class Bench(Page):
    """The running app in one browser page, with the scenario steps of the drawing checks."""

    def goto(self, path):
        self.tools.call("Page.navigate", url=self.base + path)
        self.wait_for_engine()

    def show_design(self):
        """Open the Design tab of the side panel, where the pressure ratio is."""
        self.click_text('[role="tab"]', "Design")
        self.settle(0.3)

    def wait_for_engine(self):
        """Wait until the engine frame is there and stays there (a page or level switch replaces it)."""
        deadline = time.time() + 60
        steady = 0
        while time.time() < deadline and steady < STEADY_LOOKS:
            steady = steady + 1 if self.tools.js(f"!!({FRAME})") and self.tools.js(IDLE) else 0
            time.sleep(0.2)
        self.settle()

    def frame_click(self, selector):
        assert self.tools.js(f"(() => {{ const w = {FRAME}; const b = w && w.document.querySelector({json.dumps(selector)});"
                             " if (!b) return false; b.click(); return true; })()"), selector

    def trace(self):
        return self.tools.js(f"(() => {{ const w = {FRAME}; return w && w.__charts.trace ? JSON.parse(JSON.stringify(w.__charts.trace)) : null; }})()")

    def record(self, action, seconds):
        """Install the sampler, run the action, wait, and return the frames recorded.

        A drawing still under way after `seconds` is recorded to its end: on a slow machine (a laptop
        on battery) Streamlit's rerun alone can take over a second.
        """
        assert self.tools.js(SAMPLER), "no engine frame"
        action()
        time.sleep(seconds)
        deadline = time.time() + FINISH_TIMEOUT
        while time.time() < deadline and (self.trace() or {}).get("phase") != "done":
            time.sleep(0.1)
        time.sleep(0.2)  # so that the sampler sees the finished drawing
        frames = self.tools.js(f"(() => {{ const w = {FRAME}; return w ? w.__tclog.splice(0) : null; }})()")
        assert frames, "no frames recorded"
        return frames


@pytest.fixture(scope="module")
def bench():
    with open_app() as page:
        app = Bench(page.tools, page.base)
        app.goto("/free_play?level=engineer")
        app.click(".st-key-btn_start button")
        app.settle(3.5)  # the first drawing finishes
        app.show_design()
        yield app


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


def test_every_station_label_is_inside_its_chart(bench):
    """The label of station 4, the hottest, used to be cut off at the top edge."""
    labels = bench.tools.js(f"(() => {{ const d = ({FRAME}).__charts.draw; return JSON.stringify([d.ts.labels, d.pv.labels]); }})()")
    for tops in json.loads(labels):
        assert set(tops) == {"0", "2", "3", "4", "5", "6"}
        assert min(tops.values()) >= 0, tops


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
        deadline = time.time() + FINISH_TIMEOUT
        while time.time() < deadline:  # until the first drawing is under way
            now = bench.trace()
            if now and now["run"] > before["run"] and now["progress"] > 0.05:
                break
            time.sleep(0.05)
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
    bench.go("Theory")
    bench.settle(1.0)
    bench.go("Free Play")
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
        bench.show_design()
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
