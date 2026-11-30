"""Tests for the data recorder behind the live strip charts (ui/recorder.py, SPEC 14.6 item 2)."""

from dataclasses import asdict, replace

import pytest

from thermo import EngineInputs, run_cycle
from thermo.dynamics import quasi_steady_inputs
from ui import recorder, spool

NOW = 1000.0  # s, arbitrary wall-clock time


def values(design):
    return tuple(sorted(asdict(design).items()))


@pytest.fixture
def started():
    design = EngineInputs()
    transient = spool.follow_command(None, 1.0, design.T4, 2.0, NOW)
    log, change = recorder.update((), values(design), transient, NOW)
    return design, transient, log, change


def test_log_is_empty_while_the_engine_is_stopped(started):
    _, _, log, _ = started
    assert recorder.update(log, values(EngineInputs()), None, NOW + 5.0) == ((), None)


def test_start_opens_one_segment_at_engine_time_zero(started):
    _, transient, log, change = started
    assert change is None and len(log) == 1
    assert log[0].engine_start == 0.0 and log[0].t_from == 0.0 and log[0].t_to is None
    assert recorder.update(log, log[0].design_values, transient, NOW + 1.0) == (log, None)
    assert recorder.engine_time(log, NOW + 4.5) == pytest.approx(4.5)


def test_throttle_change_closes_the_segment_without_animating(started):
    design, transient, log, _ = started
    later = spool.follow_command(transient, 0.5, design.T4, 2.0, NOW + 3.0)
    new_log, change = recorder.update(log, values(design), later, NOW + 3.0)
    assert change is None  # the spool lag itself is the transition
    assert len(new_log) == 2
    assert new_log[0].t_to == pytest.approx(3.0)
    assert new_log[1].engine_start == pytest.approx(3.0) and new_log[1].t_from == 0.0


def test_setting_change_returns_the_old_state_to_animate_from(started):
    design, transient, log, _ = started
    changed = replace(design, r_p=20.0)
    new_log, change = recorder.update(log, values(changed), transient, NOW + 4.0)
    assert change == recorder.Change(values(design), transient, pytest.approx(4.0))
    assert new_log[-1].t_from == pytest.approx(4.0) and new_log[-1].engine_start == pytest.approx(4.0)


def test_engine_time_freezes_while_paused(started):
    design, transient, log, _ = started
    paused = spool.pause(transient, NOW + 2.0)
    log, change = recorder.update(log, values(design), paused, NOW + 2.0)
    assert change is None
    assert recorder.engine_time(log, NOW + 60.0) == pytest.approx(2.0)
    resumed = spool.resume(paused, NOW + 60.0)
    log, _ = recorder.update(log, values(design), resumed, NOW + 60.0)
    assert recorder.engine_time(log, NOW + 63.0) == pytest.approx(5.0)


def test_history_is_the_cycle_at_the_exact_lag_T4(started):
    design, transient, log, _ = started
    history = recorder.history(log, NOW + 6.0)
    assert history["t"][0] == 0.0 and history["t"][-1] == pytest.approx(6.0)
    assert len(history["t"]) == int(6.0 * recorder.RATE) + 1
    for index in (0, 7, len(history["t"]) - 1):
        t = history["t"][index]
        T4 = spool.T4_at(transient, t)
        result = run_cycle(quasi_steady_inputs(design, T4))
        assert history["T4"][index] == pytest.approx(T4)
        assert history["thrust"][index] == pytest.approx(result.performance.thrust / 1000.0)
        assert history["m_dot_f"][index] == pytest.approx(result.m_dot_f)
        assert history["m_dot_a"][index] == pytest.approx(result.m_dot_a)
        assert history["T4_cmd"][index] == pytest.approx(design.T4)


def test_history_keeps_only_the_recorder_window(started):
    _, _, log, _ = started
    history = recorder.history(log, NOW + 100.0)
    assert min(history["t"]) == pytest.approx(100.0 - recorder.WINDOW)
    assert max(history["t"]) == pytest.approx(100.0)


def test_a_setting_change_shows_as_a_vertical_step(started):
    design, transient, log, _ = started
    log, _ = recorder.update(log, values(replace(design, r_p=20.0)), transient, NOW + 20.0)
    history = recorder.history(log, NOW + 25.0)
    at_change = [index for index, t in enumerate(history["t"]) if t == pytest.approx(20.0)]
    assert len(at_change) == 2
    first, second = (history["thrust"][index] for index in at_change)
    assert first != pytest.approx(second)


def test_segments_older_than_the_window_leave_the_log(started):
    design, transient, log, _ = started
    for step in range(1, 6):
        changed = replace(design, r_p=12.0 + step)
        log, _ = recorder.update(log, values(changed), transient, NOW + 20.0 * step)
    assert len(log) < 6
    assert all(segment.engine_time(segment.end_time(NOW + 100.0)) >= 100.0 - 20.0 - recorder.WINDOW for segment in log)
