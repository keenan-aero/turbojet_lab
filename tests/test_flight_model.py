"""The Test Flight aircraft and flight equations against closed forms (SPEC 17.5 and 17.10)."""

import math
from dataclasses import replace

import pytest

from analysis import flight_table as ft
from realworld import aircraft, budget, data
from realworld import flight_model as fm
from realworld.models import ILLUSTRATIVE_JET_MASS
from thermo import EngineInputs
from thermo.constants import ISA_RHO_SEA_LEVEL
from ui.state import INPUT_DEFAULTS

JET = aircraft.JET
DEFAULT = EngineInputs(**INPUT_DEFAULTS)
WEAK = budget.design_for(DEFAULT, {"blades": "cast_uncooled", "quality": "basic", "stages": "10"})
WITHIN = 0.02  # -, the SPEC 17.10 agreement
NEUTRAL = fm.Controls()


def flight_with(design=DEFAULT, engines=1, **handling):
    table = ft.build_table(design, 2.0, detail=False, grids=ft.GRIDS[:1])
    return fm.with_handling(fm.Flight(JET, table, engines), **handling)


@pytest.fixture(scope="module")
def default_flight():
    return flight_with()


def hold(power):
    return lambda state: fm.Controls(throttle=power)


# --- The aircraft -----------------------------------------------------------------------------------------


def test_every_aircraft_number_is_sourced_or_labeled_illustrative():
    assert "illustrative" in aircraft.LABEL and "not a real aircraft" in aircraft.LABEL
    for key in aircraft.SOURCES:
        assert key in data.DATA
    assert JET.empty_mass + JET.fuel_max == pytest.approx(ILLUSTRATIVE_JET_MASS)
    structure = data.value("business_jet_empty_fraction") * ILLUSTRATIVE_JET_MASS
    assert structure < JET.empty_mass < 1.2 * structure  # the rest is crew and payload
    assert 0.6 < JET.oswald < 0.9
    assert JET.CL_max == 1.6 and JET.sink_limit == pytest.approx(3.048)


def test_lift_curve_and_drag_polar():
    slope = JET.lift_slope
    a0 = math.degrees(0.105)
    assert slope == pytest.approx(a0 / (1 + a0 / (math.pi * 0.9 * JET.aspect_ratio)))
    assert fm.lift_coefficient(JET, JET.alpha_zero) == 0.0
    assert fm.lift_coefficient(JET, JET.alpha_zero + 0.1) == pytest.approx(0.1 * slope)
    top = fm.stall_angle(JET)
    assert fm.lift_coefficient(JET, top) == pytest.approx(JET.CL_max)
    assert fm.lift_coefficient(JET, top + 0.05) < JET.CL_max
    assert fm.lift_coefficient(JET, top + 1.0) == pytest.approx(JET.stalled_lift * JET.CL_max)
    assert fm.drag_coefficient(JET, 0.5) == pytest.approx(JET.CD0 + JET.k * 0.25)
    assert fm.wave_drag(JET, 0.3, 0.6) == 0.0
    assert 0.0 < fm.wave_drag(JET, 0.3, 0.84) < fm.wave_drag(JET, 0.3, 0.9) < 0.02


# --- Steady flight --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("h, V", [(1000.0, 130.0), (5000.0, 170.0), (9000.0, 210.0)])
def test_level_flight_has_lift_equal_weight_and_thrust_equal_drag(default_flight, h, V):
    fuel = 2500.0
    mass = JET.empty_mass + fuel
    power = fm.trim_power(default_flight, mass, h, V)
    state = fm.level_state(default_flight, fuel, h, V, power)
    fm.fly(default_flight, state, hold(power), 60.0)
    weight = (JET.empty_mass + state.fuel) * fm.G
    assert state.V == pytest.approx(V, rel=WITHIN) and state.h == pytest.approx(h, abs=30.0)
    assert state.lift + state.thrust * math.sin(state.alpha) == pytest.approx(weight, rel=WITHIN)
    assert state.thrust * math.cos(state.alpha) == pytest.approx(state.drag, rel=WITHIN)
    assert state.thrust == pytest.approx(fm.level_drag(JET, mass, h, V), rel=WITHIN)


@pytest.mark.parametrize("fuel", [500.0, 5000.0])
def test_the_stall_comes_at_the_stall_speed(default_flight, fuel):
    mass = JET.empty_mass + fuel
    expected = fm.stall_speed(JET, mass, 2000.0)
    assert expected == pytest.approx(math.sqrt(2 * mass * fm.G / (fm.air(2000.0)[0] * JET.wing_area * JET.CL_max)))
    state = fm.level_state(default_flight, fuel, 2000.0, 1.3 * expected, 0.0)
    fm.fly(default_flight, state, hold(0.0), 120.0, until=lambda s: s.stalled)
    assert state.stalled and state.V == pytest.approx(expected, rel=WITHIN)


def test_steady_climb_rate_is_excess_power_over_weight(default_flight):
    fuel, h, V, power = 3000.0, 2000.0, 160.0, 0.5
    mass = JET.empty_mass + fuel
    expected = fm.climb_rate(default_flight, mass, h, V, power)
    state = fm.level_state(default_flight, fuel, h, V, power)
    state.gamma = state.hold = math.asin(expected / V)
    start = state.h
    fm.fly(default_flight, state, hold(power), 10.0)
    assert expected > 5.0
    assert (state.h - start) / 10.0 == pytest.approx(expected, rel=WITHIN)
    assert state.V == pytest.approx(V, rel=0.005)  # the speed holds, so all the excess power is climb


def test_a_flameout_glides_at_the_lift_to_drag_ratio(default_flight):
    h, mass = 8000.0, JET.empty_mass
    V = fm.best_glide_speed(JET, mass, h)
    ratio = mass * fm.G / fm.level_drag(JET, mass, h, V)
    assert ratio == pytest.approx(1.0 / (2.0 * math.sqrt(JET.k * JET.CD0)), rel=0.01)  # best L/D
    state = replace(fm.level_state(default_flight, 0.0, h, V, 0.8))
    state.gamma = state.hold = -math.atan(1.0 / ratio)
    x = state.x
    fm.fly(default_flight, state, hold(1.0), 30.0)
    assert not state.lit and state.thrust == 0.0 and state.fuel_flow == 0.0
    assert state.power == pytest.approx(0.8 * math.exp(-30.0 / 2.0), rel=0.01)  # the spool runs down with tau
    assert (state.x - x) / (h - state.h) == pytest.approx(ratio, rel=WITHIN)


def test_a_banked_turn_has_the_level_turn_rate(default_flight):
    V, bank = 150.0, math.radians(30.0)
    state = fm.level_state(default_flight, 2500.0, 3000.0, V, 0.4)
    state.bank = bank
    fm.fly(default_flight, state, hold(0.4), 3.0)  # settle
    heading, speed = state.chi, state.V
    fm.fly(default_flight, state, hold(0.4), 5.0)
    expected = fm.G * math.tan(bank) / (0.5 * (speed + state.V))  # chi_dot = g*tan(phi)/V
    assert (state.chi - heading) / 5.0 == pytest.approx(expected, rel=WITHIN)
    assert abs(state.h - 3000.0) < 10.0


def test_the_step_size_is_small_enough(default_flight):
    ends = []
    for dt in (fm.DT, fm.DT / 4):
        state = fm.level_state(default_flight, 2500.0, 3000.0, 150.0, 0.6)
        fm.fly(default_flight, state, lambda s: fm.Controls(throttle=1.0, roll=0.3 if s.t < 1 else 0.0), 20.0, dt)
        ends.append(state)
    assert ends[0].V == pytest.approx(ends[1].V, rel=0.002) and ends[0].h == pytest.approx(ends[1].h, abs=2.0)


# --- Ground -----------------------------------------------------------------------------------------------------


def takeoff(flight, fuel):
    rotate = 1.1 * fm.stall_speed(JET, JET.empty_mass + fuel)
    state = fm.start_on_runway(fuel)
    return fm.fly(flight, state, lambda s: fm.Controls(throttle=1.0, pitch=1.0 if s.V > rotate else 0.0), 90.0,
                  until=lambda s: not s.on_ground or s.overrun)


def test_the_default_engine_takes_off_with_full_tanks(default_flight):
    state = takeoff(default_flight, JET.fuel_max)
    assert not state.on_ground and not state.overrun and 600.0 < state.x < JET.runway_length
    assert state.V == pytest.approx(1.2 * fm.stall_speed(JET, ILLUSTRATIVE_JET_MASS), rel=0.06)


def test_a_weak_engine_runs_out_of_runway_unless_it_flies_light_or_in_a_pair():
    weak = flight_with(WEAK)
    assert takeoff(weak, JET.fuel_max).overrun
    assert not takeoff(weak, 0.3 * JET.fuel_max).overrun
    assert not takeoff(replace(weak, engines=2), JET.fuel_max).overrun


def test_the_ground_roll_matches_the_constant_friction_estimate(default_flight):
    """Below 30 m/s lift and drag are small: m*dV/dt = T - mu*W."""
    state = fm.start_on_runway(1000.0)
    state.power = 1.0
    fm.fly(default_flight, state, hold(1.0), 5.0)
    weight = (JET.empty_mass + 1000.0) * fm.G
    thrust = default_flight.table.at(1.0, 0.0, 10.0).thrust
    assert state.V == pytest.approx((thrust - JET.mu_roll * weight) / (weight / fm.G) * 5.0, rel=WITHIN)


def test_brakes_stop_the_aircraft_in_v_squared_over_2_mu_g(default_flight):
    state = replace(fm.start_on_runway(1000.0), V=20.0, x=100.0)
    fm.fly(default_flight, state, lambda s: fm.Controls(brake=True), 60.0, until=lambda s: s.V == 0.0)
    assert state.V == 0.0
    # idle thrust pushes against the brakes, drag helps a little
    idle = default_flight.table.at(0.0, 0.0, 10.0).thrust / ((JET.empty_mass + 1000.0) * fm.G)
    assert state.x - 100.0 == pytest.approx(20.0**2 / (2 * (JET.mu_brake - idle) * fm.G), rel=0.05)


@pytest.mark.parametrize("sink, bank, crashed, hard", [(1.5, 0.0, False, False), (4.5, 0.0, False, True),
                                                       (8.0, 0.0, True, True), (1.5, 30.0, True, False)])
def test_touchdowns_are_soft_hard_or_a_crash(default_flight, sink, bank, crashed, hard):
    V = 70.0
    state = fm.level_state(default_flight, 1000.0, 0.05, V, 0.3)
    state.gamma = state.hold = -math.asin(sink / V)
    state.bank = math.radians(bank)
    fm.fly(default_flight, state, hold(0.3), 1.0, until=lambda s: s.touchdown is not None)
    assert state.touchdown["sink"] == pytest.approx(sink, rel=0.1)
    assert state.crashed == crashed and state.touchdown["hard"] == hard
    assert state.on_ground != crashed


def test_flying_into_a_hill_is_a_crash(default_flight):
    state = fm.level_state(default_flight, 1000.0, 100.0, 120.0, 0.4)
    for _ in range(600):
        fm.step(default_flight, state, fm.Controls(throttle=0.4), ground=lambda x, y: 0.5 * x)
    assert state.crashed and state.V == 0.0


# --- Limits and handling ---------------------------------------------------------------------------------------------


def test_the_mach_limiter_keeps_the_flight_inside_the_model():
    strong = flight_with(budget.design_for(DEFAULT, {"blades": "single_crystal_tbc", "quality": "advanced", "stages": "10"}), 2)
    state = fm.level_state(strong, 2000.0, 6000.0, 220.0, 1.0)
    limited = []
    fm.fly(strong, state, hold(1.0), 120.0, until=lambda s: limited.append(s.limited) or False)
    assert state.mach <= JET.mach_max and state.mach > 0.8 and limited[-1]
    assert state.power < 0.9  # full throttle is asked for, the limiter gives less
    dive = replace(fm.level_state(strong, 2000.0, 9000.0, 230.0, 1.0))
    peak = 0.0
    for _ in range(round(25 / fm.DT)):
        fm.step(strong, dive, fm.Controls(throttle=1.0, pitch=-1.0 if dive.t < 3 else 0.0))
        peak = max(peak, dive.mach)
    assert peak < 0.93 and fm.air(0.0)[1] * peak < 1.06 * ft.SPEED_MAX


def test_the_stick_centered_holds_the_path_and_auto_leveling_levels(default_flight):
    for level in (False, True):
        state = fm.level_state(default_flight, 2000.0, 3000.0, 170.0, 0.8)
        state.gamma = state.hold = math.radians(8.0)
        state.bank = math.radians(25.0)
        fm.fly(default_flight, state, lambda s: fm.Controls(throttle=0.8, level=level), 15.0)
        if level:
            assert abs(state.gamma) < math.radians(0.8) and abs(state.bank) < math.radians(0.5)
        else:
            assert state.gamma == pytest.approx(math.radians(8.0), abs=math.radians(0.5))
            assert state.bank == pytest.approx(math.radians(25.0))


def test_the_atmosphere_is_the_engine_models():
    assert fm.air(0.0)[0] == pytest.approx(ISA_RHO_SEA_LEVEL)
    assert fm.air(0.0)[1] == pytest.approx(340.3, abs=0.3)


# --- Takeoff check (SPEC 17.3) ---------------------------------------------------------------------------


def weak_flight(m_dot_a, engines=1):
    """A flight with a smaller standard engine."""
    table = ft.build_table(replace(EngineInputs(**INPUT_DEFAULTS), m_dot_a=m_dot_a), 2.0, detail=False,
                                     grids=ft.GRIDS[:1])
    return fm.Flight(aircraft.JET, table, engines)


@pytest.mark.parametrize("m_dot_a, engines, share, verdict", [
    (50.0, 1, 1.0, "ok"), (30.0, 1, 0.5, "tight"), (30.0, 1, 1.0, "long"), (30.0, 2, 1.0, "ok"), (8.0, 1, 0.5, "stuck")])
def test_takeoff_check_verdicts(m_dot_a, engines, share, verdict):
    flight = weak_flight(m_dot_a, engines)
    check = fm.takeoff_check(flight, share * aircraft.JET.fuel_max)
    assert check.verdict == verdict
    if check.distance is not None:  # the energy estimate F_net*s = m*V^2/2 with all the thrust is a lower bound
        mass = aircraft.JET.empty_mass + share * aircraft.JET.fuel_max
        assert check.distance > mass * check.speed ** 2 / 2 / check.thrust
        assert (check.distance > aircraft.JET.runway_length) == (verdict == "long")


def test_an_engine_without_thrust_cannot_take_off():
    table = ft.build_table(replace(EngineInputs(**INPUT_DEFAULTS), r_p=40.0, T4=1000.0), 2.0, detail=False)
    assert fm.takeoff_check(fm.Flight(aircraft.JET, table, 2), 1000.0).verdict == "no_thrust"


def test_an_empty_tank_is_a_flameout_and_the_engine_spools_down():
    state = fm.State(h=2000.0, V=150.0, power=1.0, fuel=0.5, on_ground=False)
    flight = weak_flight(50.0)
    fm.fly(flight, state, lambda now: fm.Controls(throttle=1.0), 2.0)
    assert not state.lit and state.thrust == 0.0 and state.fuel_flow == 0.0
    before = state.power
    fm.fly(flight, state, lambda now: fm.Controls(throttle=1.0), flight.table.tau)
    assert state.power == pytest.approx(before * math.exp(-1.0), rel=1e-6)
