"""Every comparison and unit the levels show, recomputed from the model and the sourced values (SPEC 14.2, 14.9)."""

import pytest

from realworld import data
from thermo import EngineInputs, run_cycle
from ui import content, engine_diagram, units
from ui.operating import operating_inputs

G = 9.80665  # m/s^2, standard gravity (NIST)
PRICE = 4.25  # US$/US gal, an arbitrary price for the cost checks


@pytest.fixture(scope="module")
def full_throttle():
    return run_cycle(operating_inputs(EngineInputs(), 100))


def test_temperature_conversions():
    assert units.celsius(273.15) == pytest.approx(0.0)
    assert units.fahrenheit(373.15) == pytest.approx(212.0)
    assert units.format_temperature(1400.0, "engineer") == "1,400.0 K"
    assert units.format_temperature(1400.0, "pilot") == "1,127 \u00b0C (1,400 K)"
    assert units.format_temperature(1400.0, "explorer") == "1,127 \u00b0C (2,060 \u00b0F)"


def test_thrust_comparison_is_thrust_over_a_sourced_weight(full_throttle):
    thrust = full_throttle.performance.thrust
    key, count = units.thrust_comparison(thrust)
    assert key == "car_mass"  # about 40.8 kN: under one elephant's weight, about two cars
    assert count == pytest.approx(thrust / (data.value("car_mass") * G))
    elephant = data.value("elephant_mass") * G
    assert units.thrust_comparison(2.5 * elephant) == ("elephant_mass", pytest.approx(2.5))
    small_key, small_count = units.thrust_comparison(1000.0)
    assert small_key == "horse_mass" and small_count == pytest.approx(1000.0 / (data.value("horse_mass") * G))


def test_thrust_phrases_use_the_content_words(full_throttle):
    thrust = full_throttle.performance.thrust
    count = thrust / (data.value("car_mass") * G)
    assert units.thrust_phrase(thrust) == f"It pushes as hard as {count:.1f} cars weigh."
    assert units.thrust_phrase(100.0) == "It pushes, but less than one horse weighs."


@pytest.mark.parametrize("T, expected", [
    (1400.0, ("yellow_glow_temperature", "about")),  # default T4, 1127 C: inside the 1000-1200 C yellow glow
    (1650.0, ("superalloy_melting", "hotter")),  # the blade limit is above the alloy's melting range
    (1300.0 + 273.15, ("superalloy_melting", "about")),
    (1210.0 + 273.15, ("lava_temperature", "about")),
    (1000.0, ("red_glow_temperature", "about")),  # 727 C, inside the 600-800 C red glow
    (1100.0, ("red_glow_temperature", "hotter")),  # 827 C, between the red and yellow glows
    (638.8, ("oven_max_temperature", "hotter")),  # compressor exit at the default point, 366 C
    (300.0, None),
])
def test_temperature_comparisons_follow_the_sourced_ranges(T, expected):
    assert units.temperature_comparison(T) == expected


def test_temperature_phrase_fills_the_content_template():
    assert units.temperature_phrase(1400.0) == "about as hot as rock that glows yellow"
    assert units.temperature_phrase(300.0) == ""


def test_fuel_comparisons_are_recomputed_from_fuel_flow(full_throttle):
    m_dot_f = full_throttle.m_dot_f
    liters_per_hour = m_dot_f * 3600.0 / data.value("jet_a_density") * 1000.0
    assert units.fuel_liters_per_hour(m_dot_f) == pytest.approx(liters_per_hour)
    assert units.fuel_buckets_per_minute(m_dot_f) == pytest.approx(liters_per_hour / 60.0 / (5 * 3.785411784))
    assert units.fuel_bathtubs_per_hour(m_dot_f) == pytest.approx(liters_per_hour / (70 * 3.785411784))
    assert units.fuel_cost_per_hour(m_dot_f, PRICE) == pytest.approx(liters_per_hour / 3.785411784 * PRICE)
    assert units.co2_kg_per_hour(m_dot_f) == pytest.approx(m_dot_f * 3600.0 * 3.16)


@pytest.mark.parametrize("conversion, function", [
    ("celsius", units.celsius),
    ("L_per_h", units.fuel_liters_per_hour),
    ("buckets", units.fuel_buckets_per_minute),
    ("usd_per_h", lambda m: units.fuel_cost_per_hour(m, PRICE)),
    ("co2_per_h", units.co2_kg_per_hour),
    ("cars", lambda kN: kN * 1000.0 / (data.value("car_mass") * G)),
    ("none", lambda value: value),
])
def test_browser_conversions_match_the_python_ones(conversion, function):
    spec = units.linear_spec(conversion, PRICE)
    for raw in (0.0, 0.37, 1.0, 1400.0):
        assert units.apply(spec, raw) == pytest.approx(function(raw))


def test_level_gauges_use_those_conversions():
    design = EngineInputs()
    explorer = engine_diagram.gauge_specs(design, "explorer")
    assert [spec["source"] for spec in explorer] == ["thrust", "T4", "m_dot_f"]
    assert explorer[0]["scale"] == pytest.approx(units.linear_spec("cars")["scale"])
    pilot = engine_diagram.gauge_specs(design, "pilot", PRICE)
    cost = next(spec for spec in pilot if "cost" in spec["title"])
    assert cost["scale"] == pytest.approx(units.fuel_cost_per_hour(1.0, PRICE))
    T4 = next(spec for spec in pilot if spec["source"] == "T4")
    assert T4["offset"] == -273.15 and T4["threshold"] == pytest.approx(1650.0 - 273.15)
    assert T4["range"][0] % 100 == 0 and T4["range"][1] % 100 == 0  # clean end labels


def _browser_heat_phrase(heat, T):
    """The rule in ui/engine_diagram.js heatPhrase(), repeated here to check the payload."""
    for reference in heat:
        if T > reference["high"]:
            return reference["hotter"]
        if T >= reference["low"]:
            return reference["about"]
    return ""


def _browser_push_phrase(push, thrust_kN):
    """The rule in ui/engine_diagram.js pushPhrase()."""
    for item in reversed(push["objects"]):
        count = thrust_kN * item["per_kN"]
        if count >= 1:
            return push["template"].replace("{count}", f"{count:.1f}").replace("{thing}", item["plural"])
    return push["weak"].replace("{thing}", push["objects"][0]["single"])


def test_explorer_payload_comparisons_agree_with_python():
    vocab = engine_diagram.vocabulary("explorer")
    for T in (300.0, 640.0, 1000.0, 1400.0, 1500.0, 1573.15, 1650.0, 2000.0):
        assert _browser_heat_phrase(vocab["heat"], T) == units.temperature_phrase(T)
    for thrust_N in (100.0, 3000.0, 20000.0, 40767.0, 150000.0):
        assert _browser_push_phrase(vocab["push"], thrust_N / 1000.0) == units.thrust_phrase(thrust_N)


def test_part_names_follow_the_level():
    explorer = units.section_labels("explorer")
    assert explorer["compressor"] == {"name": "The Squeezer", "real": "compressor"}
    assert explorer["exhaust plume"] == {"name": "Exhaust jet", "real": ""}
    assert units.section_labels("pilot")["inlet"] == {"name": "intake", "real": ""}
    assert units.section_labels("engineer")["inlet"] == {"name": "inlet", "real": ""}
    stations = units.station_vocabulary("pilot")
    assert stations["3"]["name"] == "compressor exit"
    assert stations["3"]["definition"] == content.definition("compressor", "pilot")
