"""Failure Modes (SPEC 14.7.4): what can go wrong, at each level's depth (ui/failure_view.py)."""

from ui import failure_view, levels, state

level = levels.current() or levels.ENGINEER
bench = state.FREE_PLAY
design = levels.level_design(bench.design_inputs(), level)
failure_view.render(level, design, bench.throttle_percent())
