# CLAUDE.md

This project is a turbojet engine test cell simulator for AME 310 (Engineering Thermodynamics) at USC, Fall 2026: an interactive Python and Streamlit virtual laboratory that models a turbojet as a chain of steady-state steady-flow devices (diffuser, compressor, combustor, turbine, nozzle), with a physics package kept strictly separate from the GUI, automated validation of mass and energy conservation and analytical results, parameter investigations, and a game layer of missions scored only on engineering criteria.

**Always follow [SPEC.md](SPEC.md).** It is the single source of truth for this project. Build in the order given in its Section 10, and never alter a physics equation to make a test pass; if an equation in the spec seems wrong, stop and explain the issue to the user.

## Phase progress log

### Phase 1: Physics core (complete, 2026-11-07, commit b8f9086)
- **Built:** the `thermo/` package and `tests/test_components.py`, `test_engine.py`, `test_conservation.py`, `test_analytical.py`.
- **Tests:** 222 pass, run with `.venv\Scripts\python -m pytest`. Section 6 items 1-6, 8 and 9 are covered. Item 7 (textbook case) is Phase 2 work and needs the user's numbers.
- **Spec changes approved by the user (SPEC.md itself is unedited):**
  - Entropy uses R_s = cp(k-1)/k in its pressure term, because the spec's cp, k and R are not exactly consistent. R = 0.287 stays in v = RT/P.
  - The whole-engine energy balance includes the shaft loss m_dot_a*w_c*(1/eta_m - 1) on the outflow side.
  - New `scale_mass_flow_with_density` input, off by default. The altitude claim in 6.8 is tested with it on; with it off, thrust rises to 11 km and is flat above.
- **Interpretations of the spec, stated to the user:**
  - "Higher eta never reduces thrust" excludes eta_b: at fixed T4, higher eta_b burns less fuel and thrust falls slightly.
  - "Thrust goes to 0" in 6.8 is read as T4 approaching the value where P5 = P0.
  - With `include_fuel_mass=False`, (1+f) is 1 everywhere and f = (cp_h*T4 - cp_c*T3)/(eta_b*LHV).
  - Two-gas entropy is accumulated station to station, with hot properties from the combustor onward.
  - When P5 <= P0, V6 = 0, T6 = T5, and nozzle s_gen is None. If T5s <= 0, P5 = 0.
  - If max T4 <= T4_idle, T4 holds at max with full spool.
  - `T_blade_limit` was added to `EngineInputs`.
  - Undefined metrics are None, such as eta_p at V0 = 0.
- **Environment:** Python 3.12.10 and Git 2.56 were installed with winget. Git identity is set for this repo only.

### SPEC Rev 1: submission requirements (2026-11-28)
- **What changed:** the instructor's rules are now SPEC Section 13, with a revision-history entry. The entry point is root `app.py`, which registers the `ui/pages/` files with `st.navigation`. `requirements.txt` holds runtime packages only, and dev tools are in `requirements-dev.txt`. `tools/export_code_pdf.py` builds the PDF, the README now exists, and `tests/test_submission.py` enforces the rules.
- **Decisions:** matplotlib stays in `requirements.txt` because `analysis/` is app-importable code. `submission/` is git-ignored, since the PDF is rebuilt right before submission.
- **Workflow:** push after every commit. Set up with `pip install -r requirements-dev.txt`. The venv was recreated on 2026-11-28.

### Phase 2: Validation and investigations (complete, 2026-11-28)
- **Built:**
  - `analysis/validation.py` holds pure `check_*` functions for SPEC 6 items 1-9, `run_all_checks()` for the Phase 5 Validation page, and an offline `main()` that writes `results/validation_report.md`.
  - `analysis/investigations.py` covers SPEC 9 items 1-7. It writes 300-dpi PNG and CSV files plus `results/investigations_summary.md`, and its summary numbers are computed from the data.
  - `analysis/textbook_case.py` holds the placeholder case.
  - `thermo/atmosphere.altitude_for_pressure()` is a new inverse ISA (no equation changed).
- **Tests:** 302 pass and 1 is skipped. The new files are `test_validation.py` (including tampered-result negative tests and a no-file-write guard), `test_investigations.py` (checks every trend the summaries state) and `test_textbook_case.py`.
- **User decision:** the textbook case (SPEC 6.7) is still blank, so `TEXTBOOK_CASE = None`. The test is skipped with a TODO, and the report shows SKIPPED (TODO). Fill in `analysis/textbook_case.py` and it runs automatically.
- **Textbook (SPEC Rev 2):** the course text is Borgnakke & Sonntag, *Fundamentals of Thermodynamics*, 10th ed. (corrected 2026-11-28). The user is filling in `analysis/textbook_case.py` themselves.
  - Web searches could not confirm the book's propulsive-efficiency definition. The case therefore states it in `propulsive_efficiency_definition`: "W_P/Q_in" is compared with eta_o and "W_P/dKE" with eta_p. If it is unset, the check fails with an instruction.
  - The B&S solution manual (6th ed., Fig. 12.9) numbers the states 1 = compressor inlet through 5 = nozzle exit, which are model stations 2 to 6. B&S use cp = 1.004, against the model's 1.005.
- **TSFC identity (SPEC Rev 2):** static TSFC = V6/(2*eta_th*LHV) is tested in `test_analytical.py`. It explains the TSFC trends in investigations 2, 4 and 5, and must be used in THEORY.md (Phase 6).
- **Investigation choices:** inv4 scales air flow with density, since altitude effects are meaningless at fixed m_dot. inv5 holds T4 at the 1650 K blade limit and shows both fixed and density-scaled air flow. inv3 adds a cruise panel.
- **Findings worth knowing for the demo:**
  - Static TSFC has a minimum in T4 and then rises.
  - TSFC falls slightly on hot days at a fixed T4.
  - The nozzle efficiency matters most at cruise, while the compressor matters most when static.
  - The two-gas model gives more thrust but even more fuel flow.
- **Figure palette:** the dataviz reference palette, light mode. Node.js isn't installed, so the palette validator wasn't run. The pre-validated reference values are used unchanged.
