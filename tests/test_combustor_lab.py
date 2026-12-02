"""The Combustor Lab zone model (SPEC 16.2.1, 16.6 and 16.7)."""

from dataclasses import replace

import pytest

from analysis import combustor_lab as cl
from realworld import combustor_zones as cz
from realworld import data
from thermo import EngineInputs, run_cycle
from thermo.components import combustor
from thermo.constants import F_STOICHIOMETRIC
from thermo.gas import gas_properties
from ui.state import INPUT_DEFAULTS

DESIGN = EngineInputs(**INPUT_DEFAULTS)
TWO_GAS = replace(DESIGN, gas_model="two_gas")
NO_FUEL_MASS = replace(DESIGN, include_fuel_mass=False)
SPLITS = [(0.20, 0.60), (0.30, 0.50), (0.40, 0.40), (0.15, 0.45), (0.25, 0.70)]


def settings_at(phi_primary, design=DESIGN, primary=cz.PRIMARY_DEFAULT, intermediate=cz.INTERMEDIATE_DEFAULT,
                m_dot_a=50.0, loss=cz.LOSS_DEFAULT):
    """Lab settings with the fuel flow that gives a primary-zone equivalence ratio."""
    fuel = phi_primary * F_STOICHIOMETRIC * primary * m_dot_a
    return cl.LabSettings(design=design, m_dot_a=m_dot_a, m_dot_f=fuel, primary=primary,
                          intermediate=intermediate, loss=loss)


def codes(state):
    return [flag.code for flag in state.flags]


# --- Sources and defaults ---------------------------------------------------------------------


def test_defaults_come_from_the_sourced_values():
    assert cz.PRIMARY_DEFAULT == data.value("combustor_primary_air") == 0.20
    assert cz.INTERMEDIATE_DEFAULT == data.value("combustor_intermediate_air") == 0.60
    assert cz.DILUTION_DEFAULT == data.value("combustor_dilution_air") == 0.20
    assert cz.LOSS_DEFAULT == data.value("combustor_pressure_loss") == 0.05
    assert (cz.LEAN_BLOWOUT, cz.LEAN_UNSTABLE) == (0.35, 0.43)
    for key in ("combustor_primary_air", "combustor_intermediate_air", "combustor_dilution_air",
                "premixed_lean_limit", "combustor_pressure_loss", "jet_a_stoichiometric_far"):
        entry = data.DATA[key]
        assert entry.source and entry.url.startswith("https://") and entry.approximate and len(entry.note) > 20


@pytest.mark.parametrize(("primary", "intermediate"), SPLITS)
def test_zone_air_fractions_sum_to_one(primary, intermediate):
    settings = cl.LabSettings(DESIGN, 50.0, 0.9, primary, intermediate)
    assert settings.primary + settings.intermediate + settings.dilution == pytest.approx(1.0, abs=1e-15)
    state = cl.evaluate(settings)
    assert state.air_admitted[0] == pytest.approx(primary)
    assert state.air_admitted[-1] == pytest.approx(1.0)
    assert all(b >= a for a, b in zip(state.air_admitted, state.air_admitted[1:]))


def test_defaults_sum_to_one():
    assert cz.PRIMARY_DEFAULT + cz.INTERMEDIATE_DEFAULT + cz.DILUTION_DEFAULT == pytest.approx(1.0)


# --- Energy: the exit is exactly the cycle's T4 --------------------------------------------------


@pytest.mark.parametrize("design", [DESIGN, TWO_GAS, NO_FUEL_MASS], ids=["cold_air", "two_gas", "no_fuel_mass"])
@pytest.mark.parametrize(("primary", "intermediate"), SPLITS)
def test_mixed_out_exit_equals_run_cycle_t4(design, primary, intermediate):
    settings = cl.LabSettings(design, 50.0, 0.9, primary, intermediate)
    state = cl.evaluate(settings)
    cycle_T4 = state.result.stations["4"].T
    assert state.T_profile[-1] == cycle_T4
    assert state.T_eq_exit + state.delta == pytest.approx(cycle_T4, abs=1e-9)
    assert state.T_exit_energy == pytest.approx(cycle_T4, rel=1e-12)  # zone-by-zone energy sum


@pytest.mark.parametrize("design", [DESIGN, TWO_GAS, NO_FUEL_MASS], ids=["cold_air", "two_gas", "no_fuel_mass"])
def test_the_cycle_burns_exactly_the_labs_fuel(design):
    for fuel in (0.3, 0.6, 0.9, 1.4):
        state = cl.evaluate(cl.LabSettings(design, 50.0, fuel))
        assert state.result.f == pytest.approx(state.f, rel=1e-12)
        assert state.result.m_dot_f == pytest.approx(fuel, rel=1e-12)


@pytest.mark.parametrize("design", [DESIGN, TWO_GAS, NO_FUEL_MASS], ids=["cold_air", "two_gas", "no_fuel_mass"])
@pytest.mark.parametrize("T4", [900.0, 1150.0, 1400.0, 1800.0])
def test_inverse_round_trips_through_the_cycle_combustor(design, T4):
    cold, hot = gas_properties(design.gas_model)
    outlet = combustor(640.0, 1200.0, T4, design.eta_b, 0.05, design.LHV, cold, hot, design.include_fuel_mass)
    back = cl.t4_from_fuel(outlet.f, design.eta_b, 640.0, design.LHV, cold, hot, design.include_fuel_mass)
    assert back == pytest.approx(T4, rel=1e-13)


def test_changing_the_split_moves_the_heat_but_not_its_total():
    totals, exits = [], []
    for primary, intermediate in SPLITS:
        state = cl.evaluate(cl.LabSettings(DESIGN, 50.0, 0.9, primary, intermediate))
        totals.append(sum(state.heat_by_zone))
        exits.append(state.T4)
        assert sum(state.heat_by_zone) == pytest.approx(0.9 * DESIGN.eta_b * DESIGN.LHV, rel=1e-12)
    assert max(exits) - min(exits) < 1e-9
    narrow = cl.evaluate(cl.LabSettings(DESIGN, 50.0, 0.9, 0.15, 0.45)).heat_by_zone
    wide = cl.evaluate(cl.LabSettings(DESIGN, 50.0, 0.9, 0.40, 0.40)).heat_by_zone
    assert narrow[0] < wide[0]  # a smaller primary zone burns less of the fuel there


# --- Temperatures ---------------------------------------------------------------------------------


def test_primary_zone_is_realistic_and_far_below_the_constant_cp_estimate():
    for thr in (50, 100):
        state = cl.evaluate(cl.from_operating_point(DESIGN, thr))
        assert state.T_primary == pytest.approx(
            cz.flame_temperature(state.eta_b * state.f / state.settings.primary, state.T3, state.P4))
        assert state.T_primary < state.T_primary_constant_cp - 500.0
        assert 1500.0 < state.T_peak < 2760.0


def test_rich_primary_moves_the_hottest_gas_downstream():
    state = cl.evaluate(cl.from_operating_point(DESIGN, 100))  # phi_p = 1.37
    assert state.phi_primary > 1.0
    assert state.x_peak > cz.PRIMARY_END
    assert state.T_peak > state.T_primary


def test_dilution_zone_cools_the_gas_toward_t4():
    for design in (DESIGN, TWO_GAS):
        state = cl.evaluate(cl.from_operating_point(design, 100))
        tail = [T for x, T in zip(state.x, state.T_profile) if x >= cz.DILUTION_SPAN[0]]
        assert all(b <= a + 1e-9 for a, b in zip(tail, tail[1:]))
        assert tail[0] > state.T4


def test_delta_is_the_constant_cp_offset():
    cold = cl.evaluate(cl.from_operating_point(DESIGN, 100))
    two_gas = cl.evaluate(cl.from_operating_point(TWO_GAS, 100))
    assert cold.delta > 50.0  # cp = 1.005 makes the gas look easier to heat than it is
    assert two_gas.delta < 0.0


# --- Lean side --------------------------------------------------------------------------------------


def test_lean_band_and_blowout_trigger_at_the_sourced_ratios():
    assert codes(cl.evaluate(settings_at(0.45))) == []
    state = cl.evaluate(settings_at(0.40))
    assert "lab_lean" in codes(state) and 0.0 < state.efficiency_factor < 1.0
    blown = cl.evaluate(settings_at(0.35))
    assert blown.flameout and "lab_flameout" in codes(blown)
    assert blown.T4 is None and blown.result is None and blown.thrust is None
    assert cl.evaluate(settings_at(0.30)).flameout
    assert cz.efficiency_factor(0.43) == 1.0 and cz.efficiency_factor(0.35) == 0.0
    assert cz.efficiency_factor(2.0) == 1.0


def test_efficiency_drop_near_the_lean_limit_lowers_thrust():
    near = cl.evaluate(settings_at(0.40))
    full = run_cycle(replace(near.result.inputs, eta_b=DESIGN.eta_b,
                             T4=cl.t4_from_fuel(near.f, DESIGN.eta_b, near.T3, DESIGN.LHV,
                                                *gas_properties(DESIGN.gas_model), True)))
    assert near.eta_b < DESIGN.eta_b
    assert near.T4 < full.stations["4"].T
    assert near.thrust < full.performance.thrust


def test_lean_sweep_ends_in_flameout():
    start = cl.from_operating_point(DESIGN, 100)
    frames = cl.sweep(start, cl.lean_target(start))
    assert len(frames) == cl.SWEEP_FRAMES
    assert not frames[0].flameout and frames[-1].flameout
    assert any("lab_lean" in codes(frame) for frame in frames)


# --- Rich side -------------------------------------------------------------------------------------


def test_rich_and_smoke_warnings_trigger_at_stoichiometric():
    assert "lab_rich" not in codes(cl.evaluate(settings_at(0.99)))
    assert "lab_rich" in codes(cl.evaluate(settings_at(1.05)))
    smoky = cl.evaluate(settings_at(3.05, primary=0.10, intermediate=0.20))  # phi 1.02 after the intermediate air
    assert smoky.phi_intermediate >= 1.0 and "lab_smoke" in codes(smoky)


def test_rich_sweep_shows_the_overtemperature_warning_and_a_longer_flame():
    start = cl.from_operating_point(DESIGN, 100)
    frames = cl.sweep(start, cl.rich_target(start))
    last = frames[-1]
    assert last.T4 == pytest.approx(DESIGN.T_blade_limit + cl.RICH_SWEEP_MARGIN, rel=1e-9)
    assert "turbine_overtemperature" in codes(last)
    assert last.flame_end > frames[0].flame_end


# --- Pressure ------------------------------------------------------------------------------------


def test_liner_pressure_drop_drives_the_jets():
    state = cl.evaluate(cl.LabSettings(DESIGN, 50.0, 0.9))
    assert state.P4 == pytest.approx(state.P3 * (1.0 - cz.LOSS_DEFAULT))
    assert state.result.stations["4"].P == pytest.approx(state.P4)
    assert state.jet_speed == pytest.approx(((2.0 * (state.P3 - state.P4) * 1000.0) / state.rho3) ** 0.5)
    ideal = cl.evaluate(cl.LabSettings(DESIGN, 50.0, 0.9, loss=0.0))
    assert ideal.jet_speed == 0.0  # no pressure drop, nothing pushes air through the holes


# --- Free Play operating point and transitions -----------------------------------------------------


def test_load_from_free_play_burns_the_same_fuel():
    for thr in (0, 50, 100):
        settings = cl.from_operating_point(DESIGN, thr)
        state = cl.evaluate(settings)
        bench = run_cycle(replace(state.result.inputs, dp_b_frac=DESIGN.dp_b_frac))
        assert state.settings.m_dot_f == pytest.approx(bench.m_dot_f, rel=1e-12)
        assert state.T4 == pytest.approx(bench.stations["4"].T, rel=1e-12)  # efficiency factor 1 here
        if DESIGN.dp_b_frac == 0.0:
            assert state.thrust < bench.performance.thrust  # the lab's 5 % loss costs thrust


def test_transition_frames_are_model_states_from_old_to_new():
    a = cl.from_operating_point(DESIGN, 50)
    b = replace(a, m_dot_f=a.m_dot_f * 1.3, primary=0.25, intermediate=0.55)
    frames = cl.transition(a, b)
    assert len(frames) == cl.TRANSITION_FRAMES
    assert frames[0].settings == a and frames[-1].settings.m_dot_f == pytest.approx(b.m_dot_f)
    for frame in frames:
        assert frame.T_profile[-1] == frame.result.stations["4"].T


def test_fuel_limit_is_the_top_of_the_t4_range():
    settings = cl.LabSettings(DESIGN, 50.0, 0.9)
    low, high = cl.fuel_limits(settings)
    assert low == 0.0
    top = cl.evaluate(replace(settings, m_dot_f=high))
    assert top.T4 == pytest.approx(cl.T4_MAX, rel=1e-9)
