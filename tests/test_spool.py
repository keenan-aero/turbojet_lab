"""Tests for ui/spool.py: spool-up playback bookkeeping (SPEC 5, 8.3 and Rev 3)."""

import math

import numpy as np
import pytest

from thermo import EngineInputs
from thermo.constants import SCRIPTED_THROTTLE_SCHEDULE, SPOOL_TAU_MAX, SPOOL_TAU_MIN, T4_IDLE
from thermo.dynamics import simulate_rk45
from ui import spool

T4_MAX = 1400.0
TAU = 2.0
NOW = 1000.0  # s, arbitrary wall-clock origin


def test_engine_start_spools_up_from_idle():
    transient = spool.follow_command(None, 1.0, T4_MAX, TAU, NOW)
    assert transient.T4_initial == pytest.approx(T4_IDLE)
    assert transient.schedule == ((0.0, 1.0),)
    assert transient.t_end == pytest.approx(spool.SETTLING_TIME_CONSTANTS * TAU)
    assert spool.elapsed(transient, NOW) == 0.0


def test_unchanged_command_keeps_the_same_playback():
    transient = spool.follow_command(None, 0.7, T4_MAX, TAU, NOW)
    assert spool.follow_command(transient, 0.7, T4_MAX, TAU, NOW + 3.0) is transient
    assert spool.follow_command(transient, 70 / 100, T4_MAX, TAU, NOW + 3.0) is transient


@pytest.mark.parametrize("change", [{"throttle": 0.5}, {"T4_max": 1500.0}, {"tau": 3.0}])
def test_any_command_change_starts_a_new_playback_from_the_t4_reached(change):
    first = spool.follow_command(None, 1.0, T4_MAX, TAU, NOW)
    later = NOW + 1.5
    command = {"throttle": 1.0, "T4_max": T4_MAX, "tau": TAU, **change}
    second = spool.follow_command(first, command["throttle"], command["T4_max"], command["tau"], later)
    assert second is not first
    assert second.start_wall == later
    reached = T4_MAX + (T4_IDLE - T4_MAX) * math.exp(-1.5 / TAU)  # exact lag solution after 1.5 s
    assert second.T4_initial == pytest.approx(reached, rel=1e-12)


def test_exact_t4_matches_the_rk45_playback_for_the_scripted_run():
    design = EngineInputs()
    transient = spool.new_transient(SCRIPTED_THROTTLE_SCHEDULE, T4_IDLE, design.T4, TAU, NOW)
    history = simulate_rk45(design, transient.schedule, transient.t_end, tau=TAU, n_output=301)
    exact = np.array([spool.T4_at(transient, t) for t in history.t])
    assert np.max(np.abs(exact - history.T4) / history.T4) < 1e-6


def test_elapsed_is_clipped_to_the_playback():
    transient = spool.new_transient(((0.0, 1.0),), T4_IDLE, T4_MAX, TAU, NOW)
    assert spool.elapsed(transient, NOW - 5.0) == 0.0
    assert spool.elapsed(transient, NOW + 100.0) == transient.t_end
    assert spool.is_settled(transient, NOW + transient.t_end)
    assert not spool.is_settled(transient, NOW + 1.0)


def test_starting_at_idle_with_zero_throttle_has_nothing_to_play():
    transient = spool.follow_command(None, 0.0, T4_MAX, TAU, NOW)
    assert spool.is_settled(transient, NOW)
    assert not spool.is_settled(spool.follow_command(None, 0.3, T4_MAX, TAU, NOW), NOW)


def test_pause_freezes_and_resume_continues_from_the_same_time():
    transient = spool.new_transient(((0.0, 1.0),), T4_IDLE, T4_MAX, TAU, NOW)
    paused = spool.pause(transient, NOW + 2.0)
    assert paused.paused_at == pytest.approx(2.0)
    assert spool.elapsed(paused, NOW + 50.0) == pytest.approx(2.0)
    assert spool.pause(paused, NOW + 9.0) is paused
    resumed = spool.resume(paused, NOW + 50.0)
    assert resumed.paused_at is None
    assert spool.elapsed(resumed, NOW + 51.0) == pytest.approx(3.0)
    assert spool.resume(resumed, NOW + 60.0) is resumed


def test_time_constant_is_clipped_to_its_range():
    assert spool.new_transient(((0.0, 1.0),), T4_IDLE, T4_MAX, 0.01, NOW).tau == SPOOL_TAU_MIN
    assert spool.new_transient(((0.0, 1.0),), T4_IDLE, T4_MAX, 99.0, NOW).tau == SPOOL_TAU_MAX


def test_sample_count_is_bounded():
    short = spool.new_transient(((0.0, 1.0),), T4_IDLE, T4_MAX, SPOOL_TAU_MIN, NOW)
    long = spool.new_transient(SCRIPTED_THROTTLE_SCHEDULE, T4_IDLE, T4_MAX, SPOOL_TAU_MAX, NOW)
    assert spool.sample_count(short) == round(short.t_end * spool.SAMPLES_PER_SECOND) + 1
    assert spool.sample_count(long) == spool.MAX_SAMPLES
