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

### Phase 7: Level framework and live graphs (complete, 2026-11-29; SPEC Rev 6 records the specifics)
- **Built:**
  - `app.py`:
    - The first screen is the level picker. Every page is registered on every run (`st.navigation(position="hidden")`), and a custom sidebar menu lists only the current level's pages.
    - The level lives in session state (`tc_level`) and in `?level=`. The sidebar radio (`level_choice`) switches level and moves to the matching page.
    - A direct link to a page without `?level=` sets the level that owns the page.
  - `ui/levels.py`: the levels, pages, roles and counterparts, and `level_design()`. Explorer and Pilot share the Free Play bench; their hidden inputs and tau run at the SPEC 4.2 defaults.
  - `ui/home.py`: the picker and the level homes. The Engineer home is the old main menu.
  - `ui/pages/explorer_engine.py`, `pilot_engine.py` and `glossary.py`: starter pages for Phases 8 and 9.
  - `content/`: `levels.md`, `<level>/*.md` (`## key` sections, `[[term|shown]]` marks, `{placeholders}`) and `glossary.yaml` (30 terms x 3 levels).
  - `ui/content.py` reads `content/` and renders hover/tap tooltips (CSS in `theme.apply_css`).
  - `analysis/readability.py`: Flesch-Kincaid, implemented directly.
  - `realworld/data.py`: `SourcedValue` entries, each researched on 2026-11-29. They cover:
    - masses: horse (UMN), car (EPA 2025 Trends), elephant (San Diego Zoo);
    - temperatures: oven (GE), red and yellow glow and lava (USGS), INCONEL 718 melting (Special Metals);
    - volumes: bucket and bathtub (EPA);
    - fuel: Jet A density (ASTM D1655 via ExxonMobil), CO2 3.16 (ICAO), fuel price $154.76/bbl (IATA, week before 2026-11-23);
    - unit definitions (NIST, EIA).
  - `ui/units.py`: the per-level formatters and comparisons, plus the linear scale/offset specs the browser applies.
  - **Live graphs (Canvas):**
    - `ui/live_charts.js` draws T-s, log P-v, temperature and pressure through the engine, the energy split, a 30 s data recorder, the specific-thrust and TSFC maps, the operating line (each map with a you-are-here marker) and a live numbers strip.
    - `ui/component_common.js` holds the shared helpers (`window.TC`). `engine_diagram.py` joins the three scripts into one `<script>`.
    - `live_samples()` sends the exact `run_cycle` state at every sample, plus paths and ideal points at 60 or fewer keyframes (13 points per path).
    - `ui/live_data.py` builds the maps, the operating line and the fixed axis ranges.
    - `ui/recorder.py` keeps a segment log per bench, re-evaluated with `run_cycle` at the exact lag T4.
    - A setting change returns a `recorder.Change`, and `engine_view` sends `previous`, so the browser animates for 0.6 s.
  - `engine_view.render_engine_component(..., level, panels, tau, fuel_price)`. The Plotly T-s and P-v diagrams moved into an expander. Diagnosis hides the energy panel.
- **Tests:** 637 pass and 1 is skipped, on both the current versions and the exact minimum versions (Streamlit 1.44, numpy 2.0, PyYAML 6.0.1).
  - New files: `test_levels.py`, `test_content.py` (FK grade 5.0 or below per Explorer file and definition), `test_realworld_data.py`, `test_units.py`, `test_live_charts.py` (arrays against `run_cycle` at sampled times) and `test_recorder.py`.
  - `test_submission.py` now covers `realworld/` and maps `yaml` to `pyyaml`.
  - The only change to an old test: `test_main_menu_lists_every_mode` picks Engineer first (user-approved).
- **Browser:** headless Edge on 1.67 and 1.44 showed zero exceptions and zero JS errors at 60 fps. Level switches keep the engine running, `?level=` survives page switches, and a 390 px phone view has no horizontal scroll. Screenshots are in `screenshots/phase7/` (git-ignored).
- **Findings:**
  - The default engine makes 40.8 kN, about 2.1 average new cars or 0.7 of an elephant, so the addendum's "8 elephants" is illustrative only (annotated in SPEC 14.2).
  - The TSFC map axis stops at 2.5x its lowest value, because TSFC diverges as thrust goes to zero.
- **Tooling notes:**
  - The Bash heredoc breaks on some apostrophes, so write edit scripts to files.
  - The file tools still turn `\uXXXX` into literal characters. Re-escape with the scratchpad `ascii_fix.py` (`chr(92)`).
  - A running server caches the joined JS at import, so restart it after editing a `.js` file.
- **Not done (planned):** Explorer lessons and activities (Phase 8), Pilot explanations and missions (Phase 9), real-world cost, building and failures (Phase 10), docs (Phase 11). At 390 px the five Engineer gauges are cramped (unchanged since Phase 4).

### SPEC Rev 7: interactive engine, part pages, missions by level (2026-11-30)
- **What changed:** the user's design extension is SPEC Section 15. It mainly extends Phase 8 (Explorer) and also touches Pilot and Engineer: clickable engine parts (7, including the shaft and fuel line) with keyboard-reachable part buttons, one part page per part and level (`?part=`), Build the Engine in three levels, a mission-select screen and new missions for each level, look and feel (44 px targets, 390 px), and tests (including a headless click-reaches-Python check and a keyboard-only run).
- **Status:** Phase 8 had not been started, so Section 15 is built into it, must tier first. The plan with tiers and estimates was given to the user on 2026-11-30.

### Phase 8, Step 8A: interactive engine and part pages (2026-11-30; must tier, first half)
- **Two-way component:** `ui/tc_component.py` declares one custom component (`declare_component("tc", path=ui/frontend)`) with a hand-written static frontend, no npm and no build. `bridge.js` speaks Streamlit's component messages; `host.js` mounts each payload in place and stops the old animation loop (`window.TC_MOUNT`). State that should survive a rerun (particles, focus, zoom) is in `window.TC_KEEP`. The payload is sent as a JSON string, and events carry a unique `seq` that `take_event` handles once, inside the widget's `on_change` (so a click updates session state before the page draws). The old `st.iframe`/`components.html` path, `page_html()` and `component_height()` are gone, and the three scripts moved to `ui/frontend/`.
- **Interactive parts (SPEC 15.2):** seven parts, including a new shaft bar and a new fuel line drawn in the cutaway. Hover shows a highlight with live readings at the level's depth; a click zooms (up to 1.45x), dims the other parts and opens a panel with "Explore ... ->". Escape or x clears the focus. Modes: `full`, `map` (part page; a click opens the part) and `follow` (taps, for 8B). `engine_view.render_part_buttons` draws real `st.button`s in a wrapping row (`theme.button_row`: a native horizontal container, or a CSS flex fallback on 1.44), plus the focused part's summary card.
- **Part page (SPEC 15.3):** `ui/pages/part.py`, URL path `part`, with `?part=` kept in step by `ui/parts.py`. A home-page link with `?part=` opens it. `ui/part_view.py` builds the three depths; `ui/part_demos.py` holds the demo maths, all through `run_cycle` or `thermo.components`. The Explorer guide is "Breezy" (`ui/guide.py`, `content/explorer/guide.md`). "Read to me" is the `speak` kind. Engineer equations moved to `ui/equations.py` (shared with the Theory page, plus shaft and fuel-line groups). `plots.ts_diagram(highlight=)` and `plots.what_if_figure` were added, and `live_charts.js` gained the `part` panel.
- **Content:** `content/<level>/part_page.md`, plus 21 files in `content/<level>/parts/`. New glossary term `fuel_line`; the shaft's Explorer name is "The Spin Rod". The Explorer reading-level test now covers subfolders.
- **Truthfulness fixes made while writing:** the nozzle demo covers only the narrowing part, because the default nozzle pressure ratio of 3.8 means the passage widens past the throat. The Pilot ram example is computed (1.6x at 250 m/s and 11 km), not "double". The turbine text says the alloy *starts* to melt at the low end of its sourced range. The no-compressor push of zero is computed from `run_cycle(r_p=1)`.
- **Tests:** 776 pass and 1 is skipped, on both the current and the minimum versions. New files: `tests/test_parts.py` and `tests/test_part_pages.py`. Old tests changed only where the API they used was removed: `page_html` became `payload_json`, `iframe` became `component_instance`, and the JS paths changed.
- **AppTest notes:** custom components appear as `component_instance`. AppTest 1.44 breaks on single-select `st.pills` (it iterates a string), so part buttons are `st.button`s. AppTest 1.44 does not stay on a page reached by `st.switch_page`, so interaction tests open the part page directly.
- **Browser (headless Edge, 1.67 and 1.44):** hover, canvas click to focus (session kept, URL unchanged), part button to focus, Explore to the part page, map click to another part, a keyboard-only run of a part page (Next, part buttons, quiz), and a 390 px check with no horizontal scroll. Zero exceptions and zero JS errors. Screenshots are in `screenshots/phase8/`.
- **Tooling:** never use `sed -i` with multi-argument scripts (one emptied `ui/plots.py`; it was restored from git). Use Python edit scripts. Static frontend files need no server restart after edits.

### Phase 8, Step 8B: missions by level (2026-11-30; must tier complete, SPEC Rev 8 records the specifics)
- **Built:**
  - `ui/frontend/slots.js` (the `slots` kind): drag and drop with Pointer Events (mouse and touch), tap a piece then a spot, and a keyboard flow. Picking a piece moves focus to the first open spot that takes it; placing it moves focus to the next piece, or to the action button. Spots are `div role=button`, because buttons must not be nested. The arrangement lives in `window.TC_KEEP`, and a new `round` from Python resets it.
  - Explorer (`ui/explorer_missions.py`, `game/build_engine.py`, `game/explorer_missions.py`):
    - Build the Engine has 3 levels (labels; pictures with shaft and fuel spots; silly pieces and stars for speed). The checker returns each mistake with a kid-friendly explanation; no compressor shows the model's zero push. A hint appears after two wrong tries, and success brings `st.balloons` and a board glow.
    - Follow the Air uses the engine's `follow` mode plus part buttons.
    - First Flight uses `realworld/models.py`: the sourced airliner T/W minimum of 0.2229 and an illustrative 14,000 kg jet need 75 % throttle.
  - Pilot (`ui/pilot_missions.py`, `game/station_detective.py`): Takeoff, Hot Day and Cruise reuse the Engineer evaluators, with plain briefings, two hints and plain debriefs (the Engineer tables sit in an expander). Station Detective checks readings by value, so equal readings are interchangeable.
  - Engineer: Predict Then Verify (`game/predict.py`, `ui/predict_view.py`) is card 7 on the Missions page.
  - `ui/level_missions.py` keeps per-level progress and the select screens. New pages are `explorer_missions` and `pilot_missions`.
- **Tests:** 900 pass and 1 is skipped, on both the current and the minimum versions.
  - New files: `test_build_engine.py` (every mistake type and its explanation and hint), `test_predict.py` (answers equal `thermo.components` at the displayed inputs; exact and +/-0.9 % pass, +/-1.1 % fails) and `test_level_missions.py` (AppTest play-throughs; board events fed to the same handlers).
  - `test_missions.py` gained the achievability and not-passed-by-default proofs for every new mission. Its select-screen test now expects card 7.
- **Browser (1.67 and 1.44):** mouse, touch and tap placement; Test Run wrong, then right; Level 2 connectors; Follow the Air by canvas taps; First Flight; Station Detective; Predict; a keyboard-only Build the Engine (Tab and Enter, 3 stars); Level 3 at 390 px with no horizontal scroll. Zero exceptions and zero JS errors.
- **Not done (should and could tiers):** Don't Melt It, exploded view, the "follow the air" parcel, cutaway toggle, Fix the Engine, Predict and Test, What Went Wrong?, Design Review, Timed Failure Diagnosis, Light It Up, engine sound, Fuel for the Trip. Recommended next: Phase 10 must items, then the overlapping should items.
- **Driver notes:** canvas taps near the axis (y = 139-161 design px) hit the shaft. Streamlit button text includes the icon name ("flag  Play").

### SPEC Rev 9: the instructor's second review (2026-12-01)
- **What changed:** Section 16 adds the Combustor Lab (Engineer), equation variable tables, readable part pages and point-to-point T-s/P-v tracing. 16.7 records model facts: the efficiency drop must act through fuel flow; Free Play's combustor loss is 0; the cold-air cp understates the hot gas; a rich primary zone at high power is normal; a 1-D model cannot compute pattern factor.
- **Scope ruling from the user:** Section 16 adds to the project; nothing from Section 14 is cut. Every Phase 10 item, the rest of Phase 9, the textbook case and Phase 11 must ship by Thu 12/3 night. Depth scales, scope doesn't: each item has a full and a smaller-but-complete fallback version. Section 15 should/could items stay last. Don't Melt It, Fuel for the Trip and Pick Your Parts are back in scope (Section 14.8).
- **Plan (approved):** C1 combustor model → C2 combustor graphic → F1 failures → C3 part pages → B1 build and budget → R1 cost and trip → P9 Pilot learn → C4 pen trace → P11 docs; T1 textbook case when the user puts the example in `reference/`.
- **Workflow (from 2026-12-01):** one branch per step, merged with `--no-ff` only after the full suite, the `venv-min` suite (UI steps) and the headless checks pass; push main and the branch; then remind the user to reboot the Streamlit Cloud app. THEORY.md grows as each step merges.

### Section 16, step C1: the Combustor Lab model (2026-12-01, branch `combustor-model`)
- **Flame temperatures (full version; no fallback needed):**
  - `tools/flame_equilibrium.py` (offline) minimizes Gibbs free energy (NASA RP-1311 method) over 14 product species with NASA TM-4513 polynomials (from Cantera's `nasa_gas.yaml` data; Cantera itself is blocked on this PC by Windows Application Control).
  - The fuel is NASA TP-2359 Jet A (liquid CH1.9067 at 298.15 K, h_f = -5059.80 cal/mol); the air is CEA dry air.
  - Validation: 14 NASA TP-2359 Jet A points within 0.7 K; Marzouk 2023 CEARUN CH4/H2 values within 2.2 K. The Gulder correlation was not used (coefficients unverifiable).
  - The app interpolates `realworld/flame_table.json` (phi 0.02-2.8, air 200-1300 K, 0.1-50 atm) through `realworld/flame_table.py`. JSON keeps the 63 KB table out of the code PDF. Gas-only equilibrium fails near phi 2.95 (O/C < 1), so the table stops at 2.8. Regenerate with `python tools/flame_equilibrium.py` (about 20 s).
- **Sources (`realworld/data.py`, Seitzman Georgia Tech AE 4451 notes, 2020):** air split 20/60/20 % (slide 4 figure: primary 20-40, intermediate+cooling 40-60, dilution ~20), lean band 0.35-0.43 (slide 4), loss 5/6/7 % (slide 10); NASA TP-2359 f_st 0.06824. `realworld/combustor_zones.py` holds the constants, the illustrative efficiency smooth step and the drawing positions.
- **Model (`analysis/combustor_lab.py`, pure):** fuel flow is the input; T4 is the closed-form inverse and `run_cycle` runs at it (f matches to 1e-17); zone T = equilibrium T of the mixture admitted so far, blended downstream of the primary toward T4, so the exit is exactly T4; delta = T4 - T_eq (+102 K cold air, -53 K two-gas at full throttle); whole loss across the liner, jet speed sqrt(2 dP/rho3) = 135 m/s at 5 %; flags lab_flameout / lab_lean / lab_rich / lab_smoke plus the cycle's warnings; transitions and sweeps are lists of full model states.
- **UI stub:** `ui/combustor_lab.py` on the Engineer combustor page above the equations: buttons (Load Free Play point, Reset, Go lean, Go rich), sliders (air, altitude, fuel, primary, intermediate, loss), readings, warnings, the T/P-along-the-combustor Plotly chart, the delta note, and the note that the lab's 5 % loss differs from Free Play's 0 %. `engine_view.render_warning_list()` is new; `render_warnings()` uses it.
- **Tests:** 996 passed, 1 skipped (new: `test_flame_temperature.py`, `test_combustor_lab.py`, `test_combustor_view.py`). Headless Edge on 1.67: lab default, blowout and rich with zero exceptions.
- **Docs:** THEORY.md started (Combustor Lab chapter, including the plain-language delta explanation for the demo); SPEC Rev 10.
- **Facts worth knowing:** default full throttle has phi_p 1.37, primary 2320 K (constant-cp formula 4185 K), hottest gas 2491 K at 32 % of the liner; idle phi_p 0.46. `reference/` is git-ignored.

### Section 16, step C2: the Combustor Lab cross-section (2026-12-01, branch `combustor-graphic`; full version)
- **Built:** `ui/frontend/combustor.js` (kind "combustor"; design grid 1200 x 500 plus a 230 px chart canvas): the annular combustor section with every part labeled (two label rows above, two below, zone names and live temperatures at the bottom; compact mode under 700 px keeps only the zones, inlet and exit labels, the zone labels in two lines), air particles by route (half the primary share drawn through the swirler), recirculation eddies, the spray, flame tongues, jets, soot, hover readouts, the Realistic look toggle (kept in TC_KEEP), the status line (most severe flag's short text from `content/engineer/combustor_lab.md` `short.*`), and `window.__combustor` for headless checks.
- **Python:** `ui/combustor_lab.py` builds the payload (`frame_payload`, `payload`; references from the default engine for particle speed, jet speed and spray density), keeps `lab_anim` {from, to, seconds, frames, round} in session state (a new round only when the controls differ from where the last animation ended; Go lean/rich set a 40-frame, 6 s sweep and round the target fuel exactly to the slider step), and caches keyframe lists with `functools.lru_cache`. The explanations (16.2.6) are content sections rendered as three zone cards, five expanders and the misconceptions box. `engine_view.render_part_picker` shows "Open the Combustor Lab" for a focused combustor at Engineer level (`engine.lab` word).
- **Model fix:** `LabState.thrust`/`tsfc` are None when the cycle has no valid value (deep in the lean band the cycle returns NaN thrust, which JSON refuses).
- **Tests:** 1002 passed, 1 skipped on current and minimum versions (new in `test_combustor_view.py`: the payload-to-JS field contract, frames equal model states, geometry from the zone module, animation rounds, explanations, the Free Play link).
- **Browser (headless Edge, 1.67 and 1.44):** frames advance (draw count and particle signature change), hover shows the zone-average reading, the realistic toggle works, the split change, flameout (unburned droplets), near-blowout (phi_p 0.39), rich (phi_p 2.11, T4 1800 K, overtemperature) and the Free Play link all work; zero exceptions, no horizontal scroll at 390 px. Screenshots: `screenshots/phase-combustor/` 01-07 (equation table and mid-trace come in C3 and C4).
- **Driver notes:** `drive_app.py` gained a `cframe` step (finds the iframe with `__combustor`). `slider_to` needs `input[type=range]`, which Streamlit 1.44 does not have: use `slider` with `times` there.
- **Known limits:** at the default airflow the near-blowout band coincides with the cycle's no-thrust region (the weak flame cannot keep the turbine driving the compressor), so the status line shows the cycle's critical "no thrust" first.

### Phase 10, step F1: failures (2026-12-01, branch `failures`)
- **Built:**
  - `realworld/blade_life.py` (rate 2^((T4 - T_limit)/15 K), TU Graz Aeroengine Safety, verified on the page; `blade_life_halving` in `realworld/data.py`). This is the fallback version: no public superalloy data at service stress for Larson-Miller.
  - `game/failures.py`: inject, faulty_design, What Went Wrong? cases, changes; bird strike reuses the middle of Engine Diagnosis's compressor fault range (0.69), overtemperature reuses the Combustor Lab's rich-sweep margin (+150 K).
  - `ui/failure_view.py`: the Failure Modes page and `render_blade_meter()`, shown on Free Play and the Engineer missions (`render_operating_point`), Fly the Engine, Explore the Engine and the simulator.
  - `ui/failure_sim.py`: the Failure Simulator on its own `SIMULATOR` bench ("sim_"); failures are applied to the design it runs, so Pilot's standard design still shows them.
  - Missions:
    - `ui/timed_diagnosis.py`: Engineer card 8, beside Predict Then Verify;
    - Pilot What Went Wrong? (`pilot_missions.py`, `WRONG` state);
    - Explorer Don't Melt It (`explorer_missions.py`; the fire-size lever is in deg C and writes the MISSION bench's T4 through `on_change`).
  - `ui/badges.py` (`award`, `earned`; same `tc_badges` key as the part pages).
- **Pages and content:**
  - New pages `failures` (all levels) and `failure_simulator` (Pilot, Engineer).
  - `LEVEL_PAGES` and `ENGINEER_MENU_CARDS` grew; `test_ui`'s main-menu count now follows `ENGINEER_MENU_CARDS`.
  - Content: `content/<level>/failures.md`, `content/<pilot|engineer>/simulator.md`, `content/engineer/timed.md`, and new sections in both `missions.md` files.
- **Tests:** 1048 passed, 1 skipped on current and minimum versions.
  - New `tests/test_failures.py`, plus Phase 10 mission tests in `test_level_missions.py` and `test_missions.py`.
  - Updated: the two select-screen tests now include the new cards.
- **Browser (1.67 and 1.44):** Failure Modes at three levels, simulator bird strike, overtemperature and flameout, the Free Play blade meter, Don't Melt It, What Went Wrong? and Timed Diagnosis all ran with zero exceptions; no horizontal scroll at 390 px. Screenshots are in `screenshots/phase10/` f01-f07.
- **Note:** the creep rule extrapolated to +150 K gives about 1000x; the docs say "enormously faster", not a precise number.

### Section 16, step C3: readable part pages and equation tables (2026-12-01, branch `part-pages`)
- **Built:**
  - `ui/variables.py`: about 40 variables; `EQUATION_SYMBOLS` keyed by each part-page equation's LaTeX (20 equations); `markdown_table()` renders with KaTeX symbols; `placeholders()` feeds the explanations.
  - `part_view.page_values()` adds every variable's live value at Engineer level, so `{T3}` and the like work in the content. Existing keys win: T4 and limit stay formatted with units.
  - Engineer part pages: what it does, key idea, (Combustor Lab), equations each with its table, notes, what this means for the engine, numbers, what-if, T-s, limits.
  - Pilot and Explorer pages get the Key idea callout after "what it does".
  - `READ_CSS` in part_view: 1.06 rem, 1.65 line height, 72ch.
- **Content:** `key_idea` in all 21 part files; `meaning` in the 7 Engineer part files (only live values, no new numbers); part_page.md titles.
- **Tests:** 1066 passed, 1 skipped on current and minimum versions. New: `tests/test_equation_tables.py` (plug-in checks at 4 operating points, live values equal the model, every equation has a table, meanings fully filled).
- **Browser (1.67 and 1.44):** tables, KaTeX and the callout render; zero exceptions; 390 px no horizontal scroll. Screenshot: `screenshots/phase-combustor/08_equation_table.png`.
- **Note:** innerText returns "KEY IDEA" (CSS uppercase), so headless greps should look for the `.tc-key` element.

### Section 16, step C4: diagrams drawn point to point (2026-12-01, branch `pen-trace`; full version)
- **Built:**
  - `engine_diagram.js` passes `target` to the charts: `sampleAt(SAMPLES, DATA.cycle, DATA.t_end)`, the exact steady state the playback ends on.
  - `live_charts.js` keeps `TC_KEEP.trace` {sig, start, speed, target, ghost}. A new target signature turns the old target into the ghost and restarts the pen; the same signature does not.
  - `drawCycle` draws the ghost, then the target paths up to the pen (process k at pen > k), states at `STATION_AT`, ideal points at `IDEAL_AT`, a pen-tip dot, and hollow live dots while the live state differs from the target.
  - `drawAlong` traces station by station.
  - Trace bar on the ts, pv and along panels: Replay plus 0.5x/1x/2x (aria-pressed); `prefers-reduced-motion` draws at once; charts keep redrawing while tracing; `window.__charts.trace` exposes {progress, speed, reduced, sig, ghost}.
- **Tests:** 1068 passed, 1 skipped on both versions. New contract tests in `test_live_charts.py`: the target is the final keyframe and equals the settled run_cycle.
- **Browser:** 1.67 (throttle change gives ghost true; replay at 0.6 s, progress 0.24; 0.5x slows it) and 1.44 (replay, then mid-trace progress 0.40 with 24 of 60 segments, then 1.0). Screenshot: `screenshots/phase-combustor/09_ts_mid_trace.png`.
- **Section 16 must tier is complete** (C1-C4). Remaining: B1, R1, P9, T1 (when the example arrives), P11.

### Phase 10, step B1: build and budget (2026-12-01, branch `build-and-budget`)
- **Exploded view:**
  - `engine_diagram.js`: `EXPLODE_OFFSETS`, an animated `explodeAmount()` kept in `TC_KEEP.explode`, each section drawn clipped and translated, the shaft whole.
  - Plume, particles and station badges are hidden while exploded; `partAt`, `partRects` and the section labels follow the offsets; `__engine.explode` is exposed.
  - Python: `interaction(..., exploded)`; `engine_view.render_exploded_toggle()` (key `tc_exploded`, shared by the three engine pages, drawn before the engine) and `render_subsystems()`.
- **How it's built:**
  - `build` sections in all 21 part files. Pilot shows its existing `materials` text plus a manufacturing-only `build` paragraph.
  - Sourced numbers in `realworld/data.py`: `leap_nozzle_parts`, `leap_nozzle_weight_saving`, `leap_nozzle_durability` (GE Reports, manufacturer claims) and `gas_turbine_blade_cost_share` (Thunder Said Energy, industrial).
  - Engineer build sections cite them through `part_view.BUILD_SOURCES`.
- **Budget Engine:**
  - `realworld/budget.py`: options, `design_for` (T4 = limit - 50 K), `build_cost`, `hourly_fuel_cost` (same formula as `ui.units`; tested).
  - `game/budget_missions.py`: TARGETS, evaluate, check, start_choices, solutions.
  - `ui/budget_view.py`: the page, the Engineer card 9 mission, and the mission view shared with Pilot.
  - New page `budget` (Pilot and Engineer menus; home cards); Pilot mission `budget`; Explorer mission `pick_parts`.
- **Tests:** 1097 passed, 1 skipped on both versions. New: `tests/test_budget.py` (unique solutions, failing starts, the outcome uses the cycle, page and missions through AppTest, build sections and sources, the exploded flag and toggle). Select-screen tests list the new cards.
- **Browser (1.67 and 1.44):** the exploded toggle reaches explode = 1, a click on the shifted turbine focuses it, the subsystems panel shows, both budget pages and the turbine build section render, and Pick Your Parts passes with single crystal; zero exceptions; 390 px no horizontal scroll. Screenshots: `screenshots/phase10/b01-b04`.

### Phase 10, step R1: cost and CO2, Fuel for the Trip, badges (2026-12-01, branch `cost-and-trip`; full version)
- **Built:**
  - `ui/cost_view.py` (Engineer operating cost on Free Play: price input sharing `controls.FUEL_PRICE_KEY`, cost per hour and per kN-hour, CO2, trip).
  - Pilot trip slider on Fly the Engine; Explorer fuel, money and CO2 counter on Explore the Engine.
  - Fuel for the Trip: `game/explorer_missions.trip_leg/plan_trip/trip_stars` and `realworld/models.py` trip constants (`cruise_thrust_required`, `airliner_lift_to_drag` sourced). The UI is a step-by-step flight with one lever (`TRIP_LEVER`).
  - Badges: `ui/badges.ORDER`; Engine Builder is awarded in `on_build_event`, Fuel Expert on landing; they show on the Explorer select screen.
- **Tests:** 1108 passed, 1 skipped on both versions. New: `tests/test_cost_and_trip.py`. The Explorer select test lists Fuel for the Trip.
- **Browser (1.67 and 1.44):** the trip lands (13 % left at 80/75/0), the Explorer counter, Pilot trip numbers and the Engineer cost section all render; zero exceptions. Screenshots: `screenshots/phase10/r01-r02`.
- **Note:** the price input stores cents, so cost tests use the rounded price.

### Phase 9 completion: Pilot learn panels (2026-12-01, branch `pilot-learn`)
- **Built:** `ui/learn.py` (`render_why`: four expanders; `render_brayton`: four step cards; `density_ratio` from the ISA). Words are in `content/pilot/engine.md` (`why.*`, `brayton.*`).
- **Truthfulness:** Pilot runs a fixed air mass flow (`scale_mass_flow_with_density` False), so thrust rises with altitude here (40.8 -> 46.4 kN at 11 km). The text says so and explains the real-engine trend; `tests/test_learn.py` guards it.
- **Tests:** 1112 passed, 1 skipped on both versions. AppTest 1.44 reports an expander with an icon as a status element, so the test reads both. Browser check on 1.67 and 1.44 with zero exceptions.
- **Workflow lesson (R1):** piping pytest into tail hides its exit code. R1 was merged with test_submission failing (README "CO2" with a subscript character) and was fixed in `fix-readme-ascii`. Always capture pytest's exit status before merging.

### Phase 11: documentation (2026-12-01, branch `docs`)
- **THEORY.md** is now the full study guide:
  - §1-6: the model, each component (equation, meaning, assumption, code), the TSFC identity derivation and its three trends, validation, trends, spool-up and the realworld modules.
  - §7-11: the earlier feature chapters, renumbered.
  - §12: likely demo questions with answers.
- **README:** compatibility note updated for the two-way component; mission lists, live-chart text and project layout updated; screenshot checklist (14 screens) and the flame-table tool added.
- **Code:** docstrings added to the UI functions that lacked them; the AST scan found no unused imports.
- **PDF:** `python tools/export_code_pdf.py` gives 134 files, about 470 pages. Rebuild it from the final commit right before submitting; `submission/` is git-ignored.
- **Remaining:** T1 (textbook case) waits for the user's example in `reference/`. Section 15 should/could extras are deferred, by the user's ruling.
- **Dates:** the revision rows and log entries for B1, R1 and P9 were first written as 2026-12-02 and corrected to 2026-12-01; everything through Phase 11 was done on 2026-12-01.

### Final round, task 1: textbook case (2026-12-06, branch `textbook-case`; SPEC Rev 19)
- **Source:** Borgnakke & Sonntag, 10th ed., Example 10.5 (`reference/Example_10_5.pdf`, git-ignored, never committed). The PDF is scanned vector text; pages were rendered with the Windows.Data.Pdf API from PowerShell (no poppler on this PC).
- **Case:** 100 kPa, 288.2 K, V0 0, r_p 10, T4 1373.2 K; book states 1-5 = stations 2-6. Compared: T3, T5, T6, P5, w_c, V6; worst 0.12 % (P5). Tolerance 0.5 % (the book carries rounded values, T2 = 556.8 vs 556.4 K exact, and uses cp 1.004). Propulsive efficiency is `NOT_APPLICABLE`.
- **Additions:** `TextbookCase.expected_P`, `expected_w_c`, `book_states`; table values print with `.6g` so the model's 1104.97 is not shown as 1105. The Validation page opens item 7 by default.
- **Tests:** 1118 passed, 0 skipped, on current and minimum versions.

### Final round, task 2: Fly the Engine air flow (2026-12-06, branch `pilot-airflow`; SPEC Rev 20)
- **Change:** `ui/learn.fly_design()` = the Pilot `level_design` plus `scale_mass_flow_with_density=True`; `ui/pages/pilot_engine.py` runs it, and `learn.render_air_flow()` shows "Air flow (actual)" with the design value under it. The thin-air panel now says thrust falls as you climb.
- **Helper fact:** the existing helper scales by ambient static density (rho0 = P0/(R*T0)) over the ISA sea-level density, not inlet stagnation density; at sea level on a standard day the factor is exactly 1, so sea-level numbers are unchanged. 40.8 kN at sea level falls to about 13.8 kN at 11 km (static, full throttle).
- **Scope:** Pilot part pages, Failure Modes, the Failure Simulator and the Pilot missions are unchanged (they still use `level_design`).

### Final round, task 3: point-to-point drawing (2026-12-06, branch `pen-trace-fix`; SPEC Rev 21; frontend only)
- **Causes (reproduced in headless Edge on 1.67 and 1.44 with a tick-label probe):** cycle-chart axes blended over the 0.6 s glide after design changes (11-13 rescales per drawing, ghost clipped); live dots blended from the previous payload; equal time per process (0.5 s blank for the static diffuser); drawing state only in the frame (page/level switch redrew); no debounce; reduced motion always instant.
- **Fix (`ui/frontend/live_charts.js`):** phases idle/tracing/done with a 250 ms pending target; axes fixed at pen start by `fitAxes` (envelope widened to the ghost and new cycle; `axesStillFit` keeps them across throttle changes); `processShares` + arc-length `drawPath`; FNV-1a hash of the path data; finished drawing in sessionStorage (`tc_trace_v1`), adopted only when the first cycle in a new frame matches; `spoolingSample` uses `info.recorded` while t < t_end; "Animate drawing" (`tc_trace_animate`).
- **Tests:** `tests/test_browser_trace.py` (10 scenarios; own Streamlit server and headless Edge/Chrome over a stdlib websocket; skips without a browser or with TC_SKIP_BROWSER) and a contract test in `test_live_charts.py`.
- **Driver notes:** a page reload is a new Streamlit session (engine stopped); 1.67 toggles are react-aria labels, so click their input; Streamlit coalesces fast slider key presses and may send a payload twice.

### SPEC Rev 22: instructor's third review, Section 17 (2026-12-19)
- **What changed:** two requests: Build the Engine fixes (F0) and "Test Flight", a 3D flight sandbox (F1-F4), then 2-3 rounds of the user's feedback on how the flying feels. Departures from the request are in SPEC 17.9.
- **User's rulings:** F0 and F1 back to back; **pause after F2** (frame rate and feel on the user's laptop) and **after F3**; the Mach 0.85 limiter message must say it is the model's validity limit; helper agents run on Sonnet or Haiku only. The tag `final-submission` never moves.

### Step F0: Build the Engine fixes (2026-12-19, branch `build-engine-fixes`; SPEC Rev 23)
- **Built:** `spots()`, `fits()`, `fitting()` in `game/build_engine.py`; level 1 silhouettes and outlines in `ui/pictures.py` (`SHAPES`, `SHAPE_COLORS`, `shape()`); `_board_slot` in `ui/explorer_missions.py`; `slots.js` gained the glide back, the nudge, `auto` (no action button, sends itself when full) and the `dedicated` level 2 layout. Guide text is per level (`build_engine.guide.1` to `.3`).
- **Export tool:** `EXCLUDED_DIRECTORIES` now has `deliverables`, `reference`, `screenshots` and `vendor`; `deliverables/` is also in `.gitignore`. The export test had failed on this PC because it counted the local `deliverables/` scripts.
- **Tests:** 1156 pass on current and minimum versions. `tests/browser.py` is the shared browser driver (moved out of `test_browser_trace.py`; real mouse, touch and keyboard input, `webgl=True` option, screenshots); new `tests/test_browser_build.py`. Set `TC_SHOTS=<folder>` to save review screenshots.
- **Speed:** the unit files run safely in parallel (8 pytest processes per version); run the browser files after them, because the drawing checks are timing-sensitive. Both versions finish in under 2 minutes.
- **Screenshots:** `screenshots/flight/f0_*` (git-ignored).

### Step F1: Test Flight models (2026-12-19, branch `flight-model`; SPEC Rev 24; no UI yet)
- **Built:** `analysis/flight_table.py` (`build_table`, `FlightTable.at/detail_at/air_flow`, `run_at` = the reference with ram air flow, `payload`); 15 sourced entries in `realworld/data.py`; `realworld/aircraft.py` (`JET`, `SOURCES`); `realworld/flight_model.py` (`Flight`, `State`, `Controls`, `step`, `fly`, closed forms, `payload`); `ui/frontend/flight_physics.js` (`window.TC_FLIGHT_PHYSICS`), the twin. Change both twins together: `tests/test_browser_flight.py` compares them.
- **Table facts:** tabulate f and V6^2 (continued below zero), never thrust; the speed axis is even in V^2; the grid refines itself (2,268, then 8,364, then 23,851 points). Default engine 0.03 % in about 1.3 s; only engines near 12 kN need the finer grids (4-7 s).
- **Flying facts (default engine, full tanks, one engine):** lift-off at about 1,100 m and 71 m/s, 3,000 m after 3.3 min, 11 km after 16 min. The weakest Budget Engines overrun the 1,524 m runway with full tanks and one engine. Two strong engines reach the Mach limiter.
- **Sources:** the research agent misread Anderson's friction table (hard turf is 0.05/0.4, not 0.02); the table was checked against the book's text. Anderson is cited by ISBN, not by a scan's link.
- **Tests:** `test_flight_table.py`, `test_flight_model.py`, `test_browser_flight.py`.
- **Drawing checks on a slow machine:** `test_browser_trace.py` failed on main too when the laptop ran on battery in the "Silent" power plan (a Streamlit rerun then takes about 1.5 s). Its recorder now waits for the drawing to finish instead of a fixed time; the assertions are unchanged. 1247 tests pass on both versions.

### Step F2: Test Flight world (2026-12-19, branch `flight-world`; SPEC Rev 25; paused here for the user's check)
- **Built:** `ui/flight.py` (payload; tables cached), `ui/pages/test_flight.py` (all levels; standard engine, 1 or 2 engines, fuel load), `content/<level>/test_flight.md` ("ui." sections go to the 3D view), `ui/frontend/flight_world.js` (scene, aircraft, cameras) and `ui/frontend/flight.js` (loop, keys, touch, cards, messages). `host.js` loads the three flight scripts only for the kind "flight".
- **Three.js r170** is in `ui/frontend/vendor/three/`. It is fetched as text and imported from a Blob, because Windows may serve .js with a type that browsers refuse for modules. `.gitattributes` keeps its bytes; `test_flight_page.py` pins the hashes. It is excluded from the code PDF and the ASCII check.
- **Flights and reruns:** the payload's `id` (engine, engines, fuel, level) decides whether a flight restarts; anything else is rebuilt around the same flight (`TC_KEEP.flight`). Leaving the page ends the flight.
- **For checks:** `window.__flight` {game, state, read(), notes(), info(), advance(seconds)}. Headless 3D is software-rendered at about 5-10 fps, so frame rate can only be judged on a real screen.
- **Tests:** `test_flight_page.py` and `test_browser_flight_page.py` (keys, readout against the physics, messages, rerun, phone). Run the latter in groups with `-k` in parallel; each group takes about 40 s (over a minute inside the full suite). 1277 tests pass on both versions.
- **Next, only after the user's feedback:** F3 (engine picker, HUD), then pause again.

### Step F3: engine picker and HUD (2026-12-19, branch `flight-hud`; SPEC Rev 26)
- **User's check of F2:** handling and controls stay as they are; about 120 fps on their laptop.
- **Built:** `ui/flight_engines.py` (picker, specs, takeoff text, remedies), `flight_model.takeoff_check` (verdicts ok, tight, long, stuck, no_climb, no_thrust; about 20 ms), `ui/frontend/flight_hud.js` (console, live T-s canvas for Engineer), `flight.hud_cells` (which instruments, units and scales per level). `budget_view.last_choices(level)` remembers the last Budget Engine design.
- **Tables:** 48 Budget designs and 50 random Free Play setups surveyed; every engine with static thrust is within 0.4 %. Engines with none are tabulated on the coarse grid only.
- **Component height:** a hidden frame no longer reports its height (`host.js`). Streamlit replaces the frame when the number of elements above it changes, so the picker sits in one `st.container()`; keep it that way, or the 3D view reloads.
- **Budget designs:** Pilot's all take off; Engineer's weakest one (cast, basic, 4 stages) with full tanks and one engine is the demo case for "can't take off".
- **Frame loop:** while a card is up (start, paused, crashed) the view redraws 10 times a second. At full rate the hidden drawing flooded the headless software renderer until the browser stopped sending frames.

### Step F4: Test Flight missions (2026-12-19, branch `flight-missions`; SPEC Rev 27)
- **Built:** `game/flight_missions.py` (start, goal, `read_log`, `judge`, best flights), `game/flight_pilots.py` (`Climber`, `Cruiser`, `Lander`, `LOG_FIELDS`), `ui/flight_missions.py` (choice, `on_event`, `judge_pending`, debrief, cards), `content/<level>/flight_missions.md`; `flight.js` has the goal line, the 1 Hz log, the end cards and "End flight".
- **Flow:** the payload's `mission` gives the browser the start state and goal. It sends `flight_log` once; the page judges it on the next run and only if its `id` is the flight on the page. Progress is in `level_missions` under `flight_<key>`, for all three levels.
- **Reasons:** `judge` returns reason keys and the words are `why.<key>`. A test checks that every key has words.
- **Facts:** idle thrust (5-6 kN) makes landing the hardest mission; two idling engines exceed the approach drag, so it flies one. Flying 237 m/s instead of 180 burns about 21 % more on the cruise, but only about 5 % per kilometer is drag; most of the rest is speeding up.
- **Tests:** `test_flight_missions.py` (each mission passed by a scripted pilot at the three fuel loads and failed by doing nothing) and `test_browser_flight_missions.py` (an autopilot in the page flies missions to their debriefs). It borrows `Cockpit` from `test_browser_flight_page.py`.
- **Suite:** 1436 tests pass on each version. The browser files run one Streamlit version at a time: 14 software-rendered browsers at once made unrelated tests time out.

### SPEC Rev 28: K.B. Aerospace redesign, Section 18 (2026-12-19, branch `kb-redesign`, two steps, one merge)
- **User's rulings:** all five decisions of the plan approved; the top-bar level selector approved; helper agents on Sonnet or Haiku only; no physics, scoring or flight-model test changes. The company names in the footer are Keenan Smith and Brandon Avelar.
- **Supersedes earlier entries:** the sidebar, the level picker page, `level_choice`, hidden engine controls running at defaults, the Test Flight picker's own choice and `makeJet` are gone.

### Section 18, step 1: brand, shell, hangar, Free Play (SPEC Rev 29)
- **Tokens:** `ui/tokens.py` is the only place for interface colors, fonts and sizes. `ui/theme.py` keeps its old names and reads them from there; `.streamlit/config.toml` must match (tested). Cardinal is a surface color only. The temperature, series and status colors are exempt and pinned by `test_brand.py`.
- **Assets:** `tools/make_brand_assets.py` makes everything in `ui/frontend/brand/` from `assets/brand/kb_logo.png`, which is never edited (hash tested).
- **Shell (`ui/shell.py`):** top bar, splash, footer, `workspace()` (main area plus side panel). `ui/style.py` has the CSS, hooked to container keys (`st-key-kb_*`).
- **Current engine (`ui/current_engine.py`):** the Free Play bench is the one engine; `install()`, `current()`, `reset()`. `levels.level_design` takes hidden engine values from it and hidden flight conditions from the defaults.
- **3D:** `three_loader.js` (`window.TC_THREE()`), `aircraft.js` (`window.TC_AIRCRAFT.make`), `hangar.js` (kind "hangar", draws only on change, still image first). `window.__hangar.read()` is for checks.

### Section 18, step 2: every page, Test Flight aircraft (SPEC Rev 30)
- **Layout (`ui/layout.py`):** `grid`, `panel`, `chip`, `mission_card`, `reading`. Use these for new pages instead of bare columns and expanders.
- **Test Flight:** `flight_world.js` uses `aircraft.js`; `flight.js` has the `QUALITY` list (shadow, reflections, then pixels); `__flight.aircraft()` reports surfaces, gear, glow and nozzles. `flight_physics.js` and `flight_model.py` are unchanged.
- **T-s "4" label:** `live_charts.js` keeps `LABEL_ROOM` above the plot and draws the labels unclipped; the Plotly diagrams use `cliponaxis=False`.
- **Keep the number of elements above a component constant:** Streamlit replaces the frame otherwise. Debriefs and notes above an engine go in a container that is always drawn.
- **Old tests changed, layout only:** `test_missions`, `test_level_missions`, `test_combustor_view`, `test_flight_missions`, `test_learn`, `test_pages` (step 2); `test_ui`, `test_levels`, `test_flight_page`, `test_browser_trace`, `test_browser_flight_missions`, `test_browser_flight_page` (step 1).
- **New tests:** `test_brand.py`, `test_shell.py` (also the current engine), `test_browser_hangar.py`, and `test_browser_pages.py` (every page of every level at 1440 and 390 px).
- **Suite:** 1550 tests pass on each version. Streamlit 1.44 nests Markdown tables one level deeper than 1.67, so CSS for them must use `:has(table)`, not `:has(> table)`.
- **Frame rate** can only be judged on the user's laptop.
