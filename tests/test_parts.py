"""Tests for the interactive parts and their pages (SPEC 15.2, 15.3 and 15.7): order, content, demos, payload.

Every demo number is checked against run_cycle or the thermo component it calls,
so the part pages never show a number the model did not compute.
"""

import json
import math
import re
from dataclasses import replace

import pytest

from realworld import data
from thermo import EngineInputs, run_cycle
from thermo.atmosphere import ambient_conditions
from ui import content, engine_diagram, equations, part_demos, part_view, parts, units
from ui.operating import operating_inputs
from ui.state import INPUT_DEFAULTS

DESIGN = EngineInputs(**INPUT_DEFAULTS)
LEVELS = ("explorer", "pilot", "engineer")
SCRIPT = engine_diagram.SCRIPT
PLACEHOLDER = re.compile(r"\{[A-Za-z_]+\}")
EXPLORER_SECTIONS = ("summary", "guide", "what", "analogy", "demo.intro", "demo.note", "missing", "quiz.question",
                     "quiz.a", "quiz.b", "quiz.c", "quiz.answer", "quiz.right", "quiz.wrong")
PILOT_SECTIONS = ("summary", "what", "materials", "wrong", "why.title", "why")
ENGINEER_SECTIONS = ("summary", "notes", "limits")
REQUIRED = {"explorer": EXPLORER_SECTIONS, "pilot": PILOT_SECTIONS, "engineer": ENGINEER_SECTIONS}


# --- Order and navigation ------------------------------------------------------------------------------


def test_seven_parts_and_the_air_path():
    assert parts.PART_KEYS == ("inlet", "compressor", "combustor", "turbine", "nozzle", "shaft", "fuel_line")
    assert parts.AIR_PATH == parts.PART_KEYS[:5]
    assert all(parts.valid_part(key) == key for key in parts.PART_KEYS)
    assert parts.valid_part("wing") is None and parts.valid_part(None) is None


def test_previous_and_next_follow_the_air():
    walked = [parts.AIR_PATH[0]]
    while parts.next_part(walked[-1]):
        walked.append(parts.next_part(walked[-1]))
    assert tuple(walked) == parts.AIR_PATH
    back = [parts.AIR_PATH[-1]]
    while parts.previous_part(back[-1]):
        back.append(parts.previous_part(back[-1]))
    assert tuple(reversed(back)) == parts.AIR_PATH
    assert parts.previous_part("inlet") is None and parts.next_part("nozzle") is None


def test_side_parts_link_back_to_the_part_they_serve():
    assert parts.back_part("shaft") == "turbine" and parts.back_part("fuel_line") == "combustor"
    for key in ("shaft", "fuel_line"):
        assert parts.previous_part(key) is None and parts.next_part(key) is None
    assert all(parts.back_part(key) is None for key in parts.AIR_PATH)


def test_station_parts_match_the_model():
    stations = [(parts.PARTS[key].station_in, parts.PARTS[key].station_out) for key in parts.AIR_PATH]
    assert stations == [("0", "2"), ("2", "3"), ("3", "4"), ("4", "5"), ("5", "6")]
    result = run_cycle(DESIGN)
    for key in parts.AIR_PATH:
        part = parts.PARTS[key]
        assert part.component in result.components
        assert part.efficiency in INPUT_DEFAULTS
    assert parts.PARTS["shaft"].efficiency == "eta_m"


def test_part_limits_are_real_warning_codes():
    source = open(engine_diagram.SCRIPT_DIR.parent.parent / "thermo" / "checks.py", encoding="utf-8").read()
    for part in parts.PARTS.values():
        for code in part.limits:
            assert f'"{code}"' in source, code


# --- Names and content ------------------------------------------------------------------------------


def test_names_follow_the_level():
    assert parts.names("compressor", "explorer") == ("The Squeezer", "compressor")
    assert parts.names("compressor", "pilot") == ("Compressor", "")
    assert parts.names("fuel_line", "explorer") == ("The Fuel Pipe", "fuel line")
    assert parts.label("shaft", "explorer") == "The Spin Rod (shaft)"
    assert engine_diagram.explore_name("compressor", "explorer") == "the Squeezer"
    assert engine_diagram.explore_name("compressor", "engineer") == "the compressor"


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("key", parts.PART_KEYS)
def test_every_part_has_its_page_text(level, key):
    text = parts.text(key, level)
    for section in REQUIRED[level]:
        assert text.get(section, "").strip(), (level, key, section)
    if level == "explorer":
        assert text["quiz.answer"] in part_view.CHOICES
        assert len({text[f"quiz.{choice}"] for choice in part_view.CHOICES}) == 3


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("key", parts.PART_KEYS)
def test_every_placeholder_on_a_part_page_is_filled_by_the_model(level, key):
    values = part_view.page_values(key, DESIGN, 100.0, level)
    for section, words in parts.text(key, level).items():
        if section.startswith("demo."):
            words = words.replace("{value}", "")  # the demo fills its own {value} as the slider moves
        assert not PLACEHOLDER.search(content.fill(words, values)), (level, key, section)


def test_quiz_answers_are_not_always_first():
    first = {key: part_view.quiz_order(key)[0] == parts.text(key, "explorer")["quiz.answer"] for key in parts.PART_KEYS}
    assert 0 < sum(first.values()) < len(first)
    assert all(sorted(part_view.quiz_order(key)) == list(part_view.CHOICES) for key in parts.PART_KEYS)


def test_explorer_quoted_numbers_come_from_the_model_and_sources():
    values = part_view.page_values("fuel_line", DESIGN, 100.0, "explorer")
    height = DESIGN.LHV * 1000.0 / (data.value("car_mass") * data.value("standard_gravity"))  # car_mass in kg
    assert values["height"] == f"{height:,.0f}"  # E = m g h with the model's LHV and the sourced car mass
    assert values["co2"] == f"{data.value('co2_per_kg_fuel'):.2f}"
    compressor = part_view.page_values("compressor", DESIGN, 100.0, "explorer")
    assert compressor["push"] == "zero"  # r_p = 1 on the ground: the model gives no thrust
    assert run_cycle(replace(DESIGN, r_p=1.0)).performance.thrust == 0.0
    ram = part_view.page_values("inlet", DESIGN, 100.0, "pilot")["ram"]
    cruise = run_cycle(replace(DESIGN, V0=250.0, altitude=11000.0))
    assert ram == f"{cruise.stations['2'].P / cruise.stations['0'].P:.2f}"
    assert 1.0 < float(ram) < 2.0  # subsonic ram rise: the Pilot text does not claim "double"


def test_side_parts_have_equation_groups():
    for key in parts.PART_KEYS:
        heading, location, group = equations.part_section(key, parts.PARTS[key].component)
        assert heading and location and group


# --- Demos: every number from the model --------------------------------------------------------------


def test_compressor_demo_uses_the_compressor_of_the_model():
    start = part_demos.compressor_demo(DESIGN, 0)
    assert start["r_p"] == 1.0 and start["T_out"] == pytest.approx(start["T_in"]) and start["P_out"] == start["P_in"]
    full = part_demos.compressor_demo(DESIGN, part_demos.PUMP_STROKES)
    station = run_cycle(DESIGN).stations
    assert full["T_out"] == pytest.approx(station["3"].T) and full["P_out"] == pytest.approx(station["3"].P)
    temperatures = [part_demos.compressor_demo(DESIGN, n)["T_out"] for n in range(part_demos.PUMP_STROKES + 1)]
    assert temperatures == sorted(temperatures)


def test_inlet_demo_matches_the_density_scaled_engine():
    assert part_demos.inlet_demo(DESIGN, 0)["fraction"] == pytest.approx(1.0)
    for altitude in part_demos.INLET_ALTITUDES[1:]:
        demo = part_demos.inlet_demo(DESIGN, altitude)
        engine = run_cycle(replace(DESIGN, altitude=altitude, scale_mass_flow_with_density=True))
        assert demo["m_dot"] == pytest.approx(engine.m_dot_a)
        assert (demo["T0"], demo["P0"]) == ambient_conditions(altitude)
    flows = [part_demos.inlet_demo(DESIGN, altitude)["m_dot"] for altitude in part_demos.INLET_ALTITUDES]
    assert flows == sorted(flows, reverse=True)  # thinner air higher up


@pytest.mark.parametrize("throttle", [0, 50, 100])
def test_combustor_turbine_shaft_and_fuel_demos_match_run_cycle(throttle):
    result = run_cycle(operating_inputs(DESIGN, throttle))
    reference = engine_diagram.glow_reference(DESIGN)
    fire = part_demos.combustor_demo(DESIGN, throttle, reference)
    assert fire["T_out"] == result.stations["4"].T and fire["m_dot_f"] == result.m_dot_f
    assert 0.0 <= fire["flame"] <= 1.0
    turbine = part_demos.turbine_demo(DESIGN, throttle)
    assert turbine["turbine_power"] == result.performance.turbine_power
    shaft = part_demos.shaft_demo(DESIGN, throttle)
    assert shaft["turbine_power"] == pytest.approx(shaft["compressor_power"])  # eta_m = 1
    fuel = part_demos.fuel_demo(DESIGN, throttle)
    assert fuel["jet"] + fuel["heat"] + fuel["other"] == pytest.approx(1.0, abs=1e-9)  # the split closes


def test_hotter_gas_gives_more_turbine_power_and_spin():
    low, high = part_demos.turbine_demo(DESIGN, 10), part_demos.turbine_demo(DESIGN, 90)
    assert high["T4"] > low["T4"] and high["turbine_power"] > low["turbine_power"] and high["spool"] > low["spool"]


def test_nozzle_demo_covers_only_the_narrowing_part():
    full = part_demos.nozzle_profile(DESIGN)
    assert full["throat"]  # nozzle pressure ratio 3.8: supersonic exit, so the passage would widen again
    assert full["speed"] == sorted(full["speed"]) and full["area"] == sorted(full["area"], reverse=True)
    assert full["area"][0] == pytest.approx(1.0)
    idle = part_demos.nozzle_profile(DESIGN, 0)
    assert not idle["throat"]
    V6 = run_cycle(operating_inputs(DESIGN, 0)).stations["6"].V
    assert idle["speed"][-1] == pytest.approx(V6)  # the last point is the nozzle exit at ambient pressure


def test_what_if_changes_only_one_input():
    base = part_demos.what_if(DESIGN, 100.0, "eta_c", DESIGN.eta_c)
    assert base["thrust"] == pytest.approx(run_cycle(DESIGN).performance.thrust / 1000.0)
    curve = part_demos.what_if_curve(DESIGN, 100.0, "eta_c")
    assert curve["value"][0] == part_demos.efficiency_range("eta_c")[0]
    assert curve["thrust"] == sorted(curve["thrust"])  # a better compressor never lowers thrust
    assert part_demos.efficiency_range("LHV") == part_demos.WHAT_IF_RANGES["LHV"]


# --- The component payload and the browser script -------------------------------------------------------


@pytest.mark.parametrize("level", LEVELS)
def test_interaction_describes_every_part(level):
    described = engine_diagram.interaction(level, values={"r_p": "12"})
    assert described["mode"] == "full" and described["order"] == list(parts.PART_KEYS)
    for key, spec in described["parts"].items():
        assert spec["name"] and spec["summary"] and "{" not in spec["summary"]
        assert (spec["station_in"], spec["station_out"]) == (parts.PARTS[key].station_in, parts.PARTS[key].station_out)
    json.dumps(described, allow_nan=False)


def test_interaction_modes_focus_and_done():
    described = engine_diagram.interaction("pilot", mode="map", focus="turbine", done=("inlet", "wing"))
    assert (described["mode"], described["focus"], described["done"]) == ("map", "turbine", ["inlet"])
    assert engine_diagram.interaction("pilot", mode="bogus")["mode"] == "full"
    assert engine_diagram.interaction("pilot", focus="wing")["focus"] is None
    assert list(engine_diagram.interaction("pilot", shown=("nozzle",))["parts"]) == ["nozzle"]


@pytest.mark.parametrize("level", LEVELS)
def test_every_word_the_script_reads_is_sent(level):
    words = engine_diagram.interaction(level)["words"]
    for key in set(re.findall(r"UI\.words\.(\w+)", SCRIPT)) | {"temperature", "shaft", "fuel", "stopped", "explore"}:
        assert key in words, (level, key)
    payload = engine_diagram.build_payload(DESIGN, False, now=0.0, level=level)
    for key in set(re.findall(r"UI\.(\w+)", SCRIPT)) - {"words"}:
        assert key in payload["interactive"], key


def test_script_part_geometry_covers_every_part():
    spans = re.search(r"var PART_SPANS = \{([^}]*)\}", SCRIPT).group(1)
    assert re.findall(r"(\w+): \[", spans) == list(parts.AIR_PATH)
    for key in ("shaft", "fuel_line"):
        assert f'part === "{key}"' in SCRIPT
    for event in ("focus", "open", "tap"):
        assert f'event: "{event}"' in SCRIPT


def test_map_payload_has_no_gauges():
    payload = engine_diagram.build_payload(DESIGN, False, now=0.0, level="pilot", gauges=False,
                                           interactive=engine_diagram.interaction("pilot", mode="map", focus="nozzle"))
    assert payload["gauges"] == [] and payload["interactive"]["mode"] == "map"


def test_units_fuel_spec_matches_the_level():
    assert engine_diagram.interaction("explorer")["fuel"]["scale"] == pytest.approx(units.fuel_buckets_per_minute(1.0))
    assert engine_diagram.interaction("pilot")["fuel"]["scale"] == pytest.approx(units.fuel_liters_per_hour(1.0))
    assert math.isclose(engine_diagram.interaction("engineer")["fuel"]["scale"], 1.0)
