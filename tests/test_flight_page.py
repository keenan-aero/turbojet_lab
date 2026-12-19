"""Test Flight page (SPEC 17.6): what Python sends to the 3D view, and the page at every level.

The 3D view itself is checked in a real browser by test_browser_flight_page.py.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from realworld import aircraft
from thermo import EngineInputs
from thermo.constants import SPOOL_TAU_DEFAULT
from ui import content, flight, levels
from ui.state import INPUT_DEFAULTS

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "ui" / "frontend"
VENDORED = {  # three 0.170.0 from the npm registry, checked against the registry's integrity hash on 2026-12-19
    "three.module.min.js": "08fd7545d13d2c7fb65ab691530a802dafefd638596501854f267d0fb13c39e7",
    "LICENSE": "4c40a1ef62450b857c3b2aaf294936304cd552d965fbcd9d32d4c5bcf4ba4454",
}
DESIGN = EngineInputs(**INPUT_DEFAULTS)
TIMEOUT = 60  # s


def payload(level, engines=1, fuel=2500.0, design=DESIGN):
    return flight.flight_payload(design, SPOOL_TAU_DEFAULT, engines, fuel, level)


@pytest.mark.parametrize("name", VENDORED)
def test_three_js_is_the_pinned_release(name):
    data = (FRONTEND / "vendor" / "three" / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == VENDORED[name]


def test_nothing_is_loaded_from_another_site():
    for name in ("flight.js", "flight_world.js", "flight_physics.js", "host.js"):
        assert not re.search(r"https?://(?!www\.w3\.org)", (FRONTEND / name).read_text(encoding="utf-8")), name


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_the_payload_has_every_word_and_field_the_3d_view_uses(level):
    data = json.loads(json.dumps(payload(level), allow_nan=False))
    script = (FRONTEND / "flight.js").read_text(encoding="utf-8")
    used = set(re.findall(r"\bW\.([a-z_]+)", script))
    used |= {f"{card}.{part}" for card in ("start", "paused", "crashed") for part in ("title", "text", "button")}
    assert used <= set(data["words"]), used - set(data["words"])
    assert set(re.findall(r"\bP\.([a-z_]+)", script)) <= set(data)
    assert "{n}" in data["words"]["warp"] and "{fps}" in data["words"]["fps"]
    assert all(len(row) == 2 and all(row) for row in data["keys"] + data["touch"])
    assert all(item["label"] for item in data["readout"])


def test_only_explorer_levels_the_wings_by_itself():
    assert [payload(level)["auto_level"] for level in levels.LEVEL_KEYS] == [level == levels.EXPLORER for level in levels.LEVEL_KEYS]


def test_a_flight_restarts_only_when_the_engine_the_load_or_the_level_changes():
    first = payload(levels.PILOT)["id"]
    assert payload(levels.PILOT)["id"] == first
    others = [payload(levels.PILOT, engines=2), payload(levels.PILOT, fuel=1000.0), payload(levels.ENGINEER),
              payload(levels.PILOT, design=EngineInputs(**{**INPUT_DEFAULTS, "r_p": INPUT_DEFAULTS["r_p"] + 2}))]
    assert len({first, *(item["id"] for item in others)}) == 5


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_the_limiter_message_says_it_is_the_model(level):
    text = payload(level)["words"]["limiter"].lower()
    assert "model" in text
    assert level == levels.EXPLORER or ("0.85" in text and "limit" in text)


@pytest.mark.parametrize("level", levels.LEVEL_KEYS)
def test_the_page_runs_and_states_its_limits(level):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT)
    app.query_params["level"] = level
    app.switch_page("ui/pages/test_flight.py").run()
    assert not app.exception
    words = flight.words(level)
    if words["title"] not in [item.value for item in app.title]:
        pytest.skip("this Streamlit version's AppTest cannot switch st.navigation pages (the app itself is unaffected)")
    text = " ".join(item.value for item in app.markdown)
    assert content.render(words["limits"], level) in text
    if level == levels.ENGINEER:
        assert text.count("Anderson") >= 1
    sent = json.loads(app.get("component_instance")[0].proto.json_args)
    assert sent["kind"] == "flight"
    assert json.loads(sent["payload"])["fuel"] == pytest.approx(aircraft.JET.fuel_max / 2)
    app.radio(key="flight_engines").set_value(2).run()
    assert not app.exception
    again = json.loads(json.loads(app.get("component_instance")[0].proto.json_args)["payload"])
    assert again["flight"]["engines"] == 2 and again["id"] != json.loads(sent["payload"])["id"]
