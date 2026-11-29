# CLAUDE.md

This project is a turbojet engine test cell simulator for AME 310 (Engineering Thermodynamics) at USC, Fall 2026: an interactive Python and Streamlit virtual laboratory that models a turbojet as a chain of steady-state steady-flow devices (diffuser, compressor, combustor, turbine, nozzle), with a physics package kept strictly separate from the GUI, automated validation of mass and energy conservation and analytical results, parameter investigations, and a game layer of missions scored only on engineering criteria.

**Always follow [SPEC.md](SPEC.md).** It is the single source of truth for this project. Build in the order given in its Sections 10 and 14.10 (Phases 7-11 add the three experience levels, live graphs and real-world engineering content of Section 14), and never alter a physics equation to make a test pass; if an equation in the spec seems wrong, stop and explain the issue to the user.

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

### Phase 3: Basic UI (complete, 2026-11-28)
- **Built:**
  - `app.py` is the main menu (cards plus sidebar navigation through `st.navigation`).
  - `ui/pages/free_play.py`. Missions, Comparison, Theory and Validation are placeholder pages for Phase 5; Comparison already lists the saved cases.
  - `ui/theme.py` holds the dark control-room tokens, the fixed blue -> orange -> white-hot temperature scale used for every temperature color, and the version-aware Streamlit helpers.
  - `ui/state.py` keeps control values in session state and re-assigns them every run, so they survive page switches.
  - `ui/operating.py` (pure) maps throttle to the steady point through `quasi_steady_inputs`.
  - `ui/controls.py` holds the console and sidebar. Its `locked` parameter is ready for Missions.
  - `ui/plots.py` (pure builders) makes the 5 gauges, T-s and log-log P-v diagrams with heat-colored paths, the station, component and conservation tables, and the metrics.
  - `ui/engine_view.py` composes the shared view.
  - `.streamlit/config.toml` sets the dark theme.
- **Behavior decisions:**
  - The engine starts STOPPED.
  - START runs at the steady point for the throttle. The SPEC 5 lag and its animation are Phase 4.
  - RESET turns the engine off and restores every control to the SPEC 4.2 defaults.
  - At V0 = 0, eta_p shows "N/A (static test)" and eta_o shows "0 (static test)".
- **Tests:** 334 pass and 1 is skipped. `tests/test_ui.py` covers the pure helpers and AppTest runs of every page and console action. The app was also driven in headless Edge over the DevTools protocol: start, the overtemperature warning, cruise, save, sidebar navigation, shutdown and reset all ran with zero exceptions.
- **Minimum versions (verified 2026-11-28; Streamlit floor raised in Phase 4):**
  - The app and suite were run on the exact floors: numpy 2.0, scipy 1.13.1, pandas 2.2.2, matplotlib 3.9, plotly 5.18 and streamlit 1.44.
  - Floors were raised from numpy 1.26 because current pyarrow (used by `st.dataframe`) needs NumPy 2.
  - `st.button(icon=)` is passed only when the installed Streamlit supports it.
  - If AppTest can't switch `st.navigation` pages (Streamlit 1.37), those tests skip with a stated reason; they all run on 1.44.
- **Source text must stay ASCII** (the PDF exporter prints other characters as <U+XXXX>; `test_submission.py` now checks this). The file tools turn `\uXXXX` escapes into literal characters, so re-escape them with `chr(92)` after writing.

### Phase 4: Animation and visuals (complete, 2026-11-28)
- **Built (SPEC Rev 3 records the user's specifics):**
  - `ui/engine_diagram.js`: client-side canvas drawing of a technical-illustration cutaway, all on a 1200 x 300 design grid. It has an inlet cone, 8 compressor stages that shorten toward the combustor, combustor cans, 3 turbine stages, and a converging-diverging nozzle.
    - The gas path is colored with the T-s heat scale.
    - Particle speeds follow continuity (u = m*v/A through the drawn annulus), anchored to V6.
    - Blade speed follows the spool level.
    - Combustor glow: orange to white-hot as fuel flow rises. It is clipped to the gas path, with a dim baseline while fuel is burning.
    - The layered plume's length scales with V6 and its color follows T6. No shock diamonds.
    - Station badges show T, P and V on hover or click.
    - Five canvas gauges follow the playback.
    - `window.__engine` exposes the playback state for browser checks.
  - `ui/engine_diagram.py` builds the payload: samples, gauge specs and theme. Rendering uses `st.iframe(height="content")` when available, otherwise `components.v1.html` at a fixed 580 px.
  - `ui/spool.py` (pure) handles playback bookkeeping:
    - It keeps a wall-clock start and the exact-lag T4 for mid-transient restarts.
    - `follow_command` is idempotent.
    - A transient that starts at its target is settled at once.
  - `thermo.dynamics.simulate_rk45` gained an optional `T4_initial`.
  - Spool time constant `tau` control (Advanced); PAUSE/RESUME SPOOL and RUN TIME HISTORY console buttons.
  - The Sankey uses an acyclic layout with short labels and hover definitions. Compressor work is shown entering and leaving the hot gas, so the diagram closes exactly. It is not drawn when any flow is negative (drag).
  - Time-history plot (SPEC 8.4).
  - The source PDF now includes `.js` files.
- **Decisions:**
  - The Plotly gauges were replaced by canvas gauges inside the component, because the gauges must follow the JS playback.
  - Everything below the engine shows the steady target point.
  - Playback runs 7*tau past the last command, and its last sample is snapped exactly onto the steady point.
  - RUN TIME HISTORY sets the throttle to 70 % (the final command), so the controls match where the run ends.
- **Streamlit:** `components.v1.html` is deprecated in 1.67 ("removed after 2026-06-01"), so `st.iframe` is used when present. The floor moved to 1.44 because 1.37 to 1.43 show a "Page not found" dialog on deep links to `st.navigation` pages (probed version by version).
- **Tests:** 372 pass and 1 is skipped, both on the current versions and on the exact minimum versions.
  - New files: `tests/test_spool.py`, `tests/test_engine_diagram.py` (including the Python/JS payload contract and nozzle-shape checks), the Sankey closure and time-history tests in `test_ui.py`, and AppTest runs of pause, mid-spool throttle changes and RUN TIME HISTORY.
  - The browser walkthrough ran on 1.67 and 1.44 with zero JS errors.
- **Review screenshots:** `screenshots/phase4/` (git-ignored): idle, spooling up, full throttle, overtemperature.

### Phase 5: Game layer, Comparison Lab, Theory and Validation pages (complete, 2026-11-28)
- **Built (SPEC Rev 4 records the user's specifics and the mission table in 8.5):**
  - `ui/state.py` is now a `Bench` class. `FREE_PLAY` ("ctl_") and `MISSION` ("msn_") are separate, so missions never change the Free Play setup.
  - `game/scoring.py` holds the Criterion, ScoreItem and Debrief records and the point formulas.
  - `game/missions.py` defines the 6 missions. Each has a setup, an unlocked set, an evaluator and a SciPy optimum. `enforce()` re-imposes locked controls before scoring.
  - `game/diagnosis.py` draws random faults, works out each component's efficiency from the station data, and writes hints and the debrief.
  - `ui/mission_state.py` keeps best scores, completion and attempts. Submit is refused until the engine is running and the spool-up has settled.
  - `ui/mission_view.py` draws mission select, the briefing, locked controls, scoring and the debrief.
  - `ui/comparison.py` and the Comparison page: presets, table, overlaid T-s and the one-line explanation.
  - Theory page: LaTeX by component with code locations.
  - Validation page: `st.cache_data`, a rerun button, plots, and the textbook case as PENDING.
- **Mission targets (verified on the slider grids):**

  | Mission | Passing settings | Score |
  |---|---|---|
  | First Light | r_p 6 | 100 |
  | Takeoff | r_p 10, T4max 1540 | 96.2 |
  | Fuel Miser | r_p 36.5, T4max 1400 | 99.9 |
  | Hot Day | r_p 11, T4max 1610 | 99.0 |
  | Cruise | r_p 40, throttle 55 % | 100 |

  Diagnosis: 100/70/45/25/10 by guess.
- **Physics correction:** the SPEC 8.5 text for First Light ("low r_p + low T4 gives no thrust") is backwards for this model. A high r_p at idle leaves P5 < P0 (no thrust above r_p 19.7). The spec is annotated rather than rewritten.
- **Diagnosis identifiability:** each fault leaves the engine valid with no warnings. Each device's worked efficiency equals its true value exactly. `test_missions.py` fits each candidate component to the station data with `minimize_scalar`, and only the true one fits.
- **Tests:** 432 pass and 1 is skipped, on both the current and the exact minimum versions (Streamlit 1.44). New files: `tests/test_missions.py` (51 tests: SciPy achievability, start fails, locks, score bounds, debrief numbers, diagnosis fits and hints, AppTest play-throughs) and `tests/test_pages.py`.
- **Live play-through (headless Edge, Streamlit 1.67):** all 6 missions completed in one session, with zero exceptions. Screenshots are in `screenshots/phase5/` (git-ignored).

### SPEC Rev 5: experience levels, live graphs, real-world content (2026-11-29)
- **What changed:** after the progress meeting the instructor asked for three experience levels (Explorer, Pilot, Engineer), live graphs and real-world engineering content (cost, building an engine, failure modes). The addendum is merged as SPEC Section 14 with a revision-history entry, and `SPEC_ADDENDUM_LEVELS.md` is deleted.
- **Phase 6 (documentation) was never run.** It is now Phase 11 (SPEC 14.10), so the documents describe the final app.
- **Deadline:** the project is due 2026-12-04. Every phase must end deployable (`streamlit run app.py` and Streamlit Community Cloud).
- **Plan agreed with the user:** Phase 7 framework and live graphs; Phase 8 Explorer; Phase 9 Pilot; Phase 10 real-world (it also takes the simplified Budget Engine and the failure-diagnosis challenge from Phase 9); Phase 11 documentation. Each phase has must/should/could tiers so cuts are possible.
