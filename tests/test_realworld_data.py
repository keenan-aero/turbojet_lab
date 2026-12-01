"""Tests for the sourced real-world values (SPEC 14.1 rule 3, 14.7 and 14.9)."""

import math

import pytest

from realworld import data

KEYS = sorted(data.DATA)


@pytest.mark.parametrize("key", KEYS)
def test_every_entry_has_a_value_units_source_year_and_flag(key):
    entry = data.DATA[key]
    assert entry.label
    assert isinstance(entry.value, (int, float)) and math.isfinite(entry.value)
    assert entry.low <= entry.value <= entry.high
    assert entry.units
    assert entry.source
    assert entry.url.startswith("https://")
    assert 1900 < entry.year <= 2026
    assert isinstance(entry.approximate, bool)


@pytest.mark.parametrize("key", [key for key in KEYS if data.DATA[key].approximate])
def test_approximate_values_say_how_they_were_read(key):
    assert len(data.DATA[key].note) > 20


def test_unit_definitions_are_exact():
    assert data.value("pound") == 0.45359237
    assert data.value("us_gallon") == 3.785411784
    assert data.value("standard_gravity") == 9.80665
    assert data.value("barrel") == 42.0
    for key in ("pound", "us_gallon", "standard_gravity", "barrel"):
        assert not data.DATA[key].approximate


def test_values_match_what_their_sources_state():
    assert data.value("car_mass") == pytest.approx(4354 * 0.45359237)  # EPA, model year 2024
    assert data.value("horse_mass") == pytest.approx(1133 * 0.45359237)  # UMN saddle-type average
    assert data.value("elephant_mass") == 6000.0  # San Diego Zoo, adult male average
    assert data.value("lava_temperature") == 1170.0  # USGS, Kilauea eruption temperature
    assert data.value("oven_max_temperature") == pytest.approx((550 - 32) / 1.8)  # GE, 550 F
    assert data.DATA["superalloy_melting"].low == 1260.0  # INCONEL 718 solidus
    assert data.value("co2_per_kg_fuel") == 3.16  # ICAO
    assert data.value("jet_fuel_price") == pytest.approx(154.76 / 42)  # IATA, $/bbl to $/gal
    assert data.value("bucket_volume") == pytest.approx(5 * 3.785411784)
    assert 775.0 <= data.value("jet_a_density") <= 840.0  # ASTM D1655 limits


def test_citation_names_the_source_and_year():
    line = data.citation("jet_fuel_price")
    assert "IATA" in line and "2026" in line and "approximate" in line


def test_airliner_thrust_to_weight_and_the_takeoff_rule():
    from realworld import models

    entry = data.DATA["airliner_thrust_to_weight"]
    assert (entry.value, entry.low, entry.high) == (0.2229, 0.2229, 0.360)  # A340-300E to Tu-154B (Wikipedia table)
    assert entry.approximate and "wikipedia.org" in entry.url
    required = models.takeoff_thrust_required()
    assert required == pytest.approx(0.2229 * models.ILLUSTRATIVE_JET_MASS * 9.80665)
    assert models.can_take_off(required) and not models.can_take_off(required * 0.99)
    assert "illustrative" in models.ILLUSTRATIVE_JET_LABEL and "rule of thumb" in models.RULE_OF_THUMB_LABEL
