"""Validation page (SPEC 8.8). Built in Phase 5."""

from ui.pages.placeholder import render_placeholder

render_placeholder(
    "Validation",
    5,
    "Runs the SPEC Section 6 checks live (mass and energy conservation, second law, Brayton efficiency, "
    "optimal pressure ratio, textbook case, limiting behavior, spool-up stability) and shows pass/fail "
    "with residuals and plots. The offline report is already in results/validation_report.md.",
)
