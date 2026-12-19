"""The Test Flight engine tables against run_cycle (SPEC 17.4 and 17.10)."""

import json
import math
import random
from dataclasses import replace

import pytest

from analysis import flight_table as ft
from realworld import budget
from thermo import EngineInputs, run_cycle
from thermo.constants import T4_IDLE
from thermo.dynamics import commanded_T4
from ui import learn
from ui.state import INPUT_DEFAULTS

DEFAULT = EngineInputs(**INPUT_DEFAULTS)
ENGINES = {
    "default": DEFAULT,
    "weakest budget": budget.design_for(DEFAULT, {"blades": "cast_uncooled", "quality": "basic", "stages": "10"}),
    "best budget": budget.design_for(DEFAULT, {"blades": "single_crystal_tbc", "quality": "advanced", "stages": "10"}),
    "r_p 40": replace(DEFAULT, r_p=40.0, T4=1700.0),
    "two gas": replace(DEFAULT, r_p=30.0, T4=1600.0, gas_model="two_gas", dp_b_frac=0.05),
    "no fuel mass": replace(DEFAULT, include_fuel_mass=False),
    "below idle": replace(DEFAULT, T4=850.0),
}


@pytest.fixture(scope="module", params=ENGINES)
def table(request):
    return ft.build_table(ENGINES[request.param], tau=2.0)


def test_thrust_and_fuel_flow_match_run_cycle_at_random_points(table):
    """The requirement: within 0.5 %, at points other than the ones the builder checks."""
    assert ft.ACCURACY == 0.005
    assert ft.measured_error(table, count=300, seed=2026) < ft.ACCURACY
    assert table.error < ft.ACCURACY


def test_air_flow_and_T4_match_run_cycle(table):
    draw = random.Random(7)
    for _ in range(60):
        node = (draw.random(), draw.uniform(0, 15000), draw.uniform(0, 290))
        exact, point = ft.run_at(table.design, *node), table.at(*node)
        assert point.m_dot_a == pytest.approx(exact.m_dot_a, rel=0.002)
        assert point.T4 == pytest.approx(exact.stations["4"].T)


def test_display_values_match_run_cycle(table):
    draw = random.Random(8)
    for _ in range(40):
        node = (draw.random(), draw.uniform(0, 11000), draw.uniform(0, 290))
        stations = run_cycle(ft.flight_inputs(table.design, *node)).stations
        shown = table.detail_at(*node)
        for name in ("T2", "T3", "T5", "T6"):
            if stations["5"].P > stations["0"].P * 1.2:  # an engine that makes a jet
                assert shown[name] == pytest.approx(stations[name[1]].T, rel=0.01), name
        assert shown["s3"] == pytest.approx(stations["3"].s - stations["0"].s, abs=0.01)


def test_at_rest_the_air_flow_is_the_one_fly_the_engine_uses():
    table = ft.build_table(DEFAULT, 2.0, detail=False)
    for altitude in (0.0, 4000.0, 11000.0, 15000.0):
        pilot = run_cycle(replace(learn.fly_design(DEFAULT), altitude=altitude, V0=0.0))
        assert table.at(1.0, altitude, 0.0).m_dot_a == pytest.approx(pilot.m_dot_a, rel=1e-6)
        assert table.at(1.0, altitude, 0.0).thrust == pytest.approx(pilot.performance.thrust, rel=ft.ACCURACY)


def test_ram_compression_raises_the_air_flow_at_speed():
    table = ft.build_table(DEFAULT, 2.0, detail=False)
    flows = [table.at(1.0, 5000.0, speed).m_dot_a for speed in (0, 100, 200, 280)]
    assert flows == sorted(flows) and flows[-1] > 1.2 * flows[0]


def test_the_design_altitude_speed_and_density_option_are_replaced():
    changed = replace(DEFAULT, altitude=9000.0, V0=200.0, delta_T_amb=20.0, scale_mass_flow_with_density=True)
    for name in ("thrust", "m_dot_a", "m_dot_f"):
        values = [getattr(ft.build_table(design, 2.0, detail=False, grids=ft.GRIDS[:1]).at(0.7, 3000.0, 150.0), name)
                  for design in (DEFAULT, changed)]
        assert values[0] == pytest.approx(values[1])


def test_power_is_the_throttle_in_steady_running():
    table = ft.build_table(DEFAULT, 2.0, detail=False)
    for throttle in (0.0, 0.3, 1.0):
        assert table.at(throttle, 0.0, 0.0).T4 == pytest.approx(commanded_T4(throttle, DEFAULT.T4))
    assert table.at(0.0, 0.0, 0.0).T4 == T4_IDLE


def test_no_jet_means_no_jet_thrust():
    design = ENGINES["weakest budget"]
    table = ft.build_table(design, 2.0, detail=False)
    exact = ft.run_at(design, 0.0, 0.0, 80.0)
    point = table.at(0.0, 0.0, 80.0)
    assert not point.jet and "no_nozzle_pressure_ratio" in [warning.code for warning in exact.warnings]
    assert point.thrust == pytest.approx(exact.performance.thrust, abs=0.005 * table.static_thrust) and point.thrust < 0


def test_the_payload_is_strict_json_and_light(table):
    text = json.dumps(ft.payload(table), allow_nan=False)
    assert len(text) < 800_000
    assert len(ft.payload(table)["f"]) == math.prod(table.shape)


OFFERED = {f"{'-'.join(choice.values())}": budget.design_for(DEFAULT, choice) for choice in budget.all_choices()}


@pytest.mark.parametrize("name", OFFERED)
def test_every_budget_and_pick_your_parts_engine_meets_the_accuracy(name):
    assert ft.build_table(OFFERED[name], 2.0, detail=False).error <= ft.ACCURACY


@pytest.mark.parametrize("seed", range(6))
def test_random_free_play_engines_meet_the_accuracy(seed):
    draw = random.Random(seed)
    changes = {"r_p": draw.uniform(2, 30), "T4": draw.uniform(1200, 2000), "m_dot_a": draw.uniform(10, 200),
               "eta_c": draw.uniform(0.75, 1), "eta_t": draw.uniform(0.75, 1), "eta_n": draw.uniform(0.7, 1),
               "gas_model": draw.choice(["cold_air", "two_gas"])}
    table = ft.build_table(EngineInputs(**{**INPUT_DEFAULTS, **changes}), 2.0, detail=False)
    assert table.static_thrust > 0.0 and table.error <= ft.ACCURACY
