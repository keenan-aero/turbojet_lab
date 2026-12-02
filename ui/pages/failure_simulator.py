"""Failure Simulator (SPEC 14.7.4): inject a failure into a running engine (ui/failure_sim.py)."""

from ui import failure_sim, levels

level = levels.current() or levels.ENGINEER
failure_sim.render(level if level != levels.EXPLORER else levels.PILOT)
