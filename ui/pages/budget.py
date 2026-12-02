"""Budget Engine (SPEC 14.7.3): technology choices against cost (ui/budget_view.py)."""

from ui import budget_view, levels

level = levels.current() or levels.ENGINEER
budget_view.render_page(level if level != levels.EXPLORER else levels.PILOT)
