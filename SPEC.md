# SPEC: Jet Engine Test Cell — AME 310 Thermodynamics Virtual Laboratory

> This file is the single source of truth for the project. Read it fully before writing any code.
> Build in the phases listed in Section 10 and Section 14.10 (Rev 5); Phase 8 also includes Section 15 (Rev 7). Section 16 (Rev 9) is built next, before the remaining Phase 9 and 10 work; Phase 11 stays last. Section 17 (Rev 22) is built after the submission, in the order of 17.11. Section 18 (Rev 28) comes after it, in the order of 18.8. Do not start a phase until the previous phase's tests pass.

## Revision history

| Rev | Date | Change |
|---|---|---|
| 0 | 2026-11-07 | Original specification, used for Phase 1. |
| 1 | 2026-11-28 | Added the instructor's submission requirements as Section 13. The entry point is now `app.py` at the repo root, started with `streamlit run app.py`. `requirements.txt` lists only runtime packages, and `pytest` and other dev tools move to `requirements-dev.txt`. Added deployment-safe code rules, `tools/export_code_pdf.py` (which builds `submission/source_code.pdf`), and the README contents. Sections 2, 3, 6, 8.1, 8.8, 9 and 10 now match. |
| 2 | 2026-11-28 | Corrected the course textbook to Borgnakke & Sonntag, *Fundamentals of Thermodynamics*, 10th ed. (Section 6 item 7). The student enters the textbook case in `analysis/textbook_case.py`, including which propulsive-efficiency definition the book uses. Added the static-test identity TSFC = V6/(2·η_th·LHV): it is tested (Section 6) and used to explain the TSFC trends in the investigations summary (Section 9) and THEORY.md (Section 12). |
| 3 | 2026-11-28 | Phase 4 specifics from the user. (a) The engine cross-section is a side-view cutaway in the style of a technical illustration on the dark theme. It shows an inlet cone, distinct compressor stages that get shorter toward the combustor, combustor cans, turbine stages and a converging-diverging nozzle (the model assumes full expansion). Every section is colored with the T-s temperature scale. The combustor glows orange to white-hot as fuel flow increases. The exhaust plume's length scales with V6 and its color follows T6, with no shock diamonds. Hovering a station label shows its T, P and V. (b) All animation runs client-side in the HTML/JS component (`ui/engine_diagram.js`). Python computes each spool-up transient once with `solve_ivp` when the command changes and sends only the states. The browser plays them back in real time, and Streamlit reruns never drive the animation. (c) As a consequence, the five gauges are drawn inside that component so they follow the playback; they replace the Plotly indicators of Section 8.2. (d) Pause/resume are console buttons that freeze the playback clock. The spool time constant τ is a control. The scripted time history also plays on the engine. (e) The source PDF now includes `.js` files (Section 13). Sections 3, 5, 8.2, 8.3, 8.4 and 13 now match. |
| 4 | 2026-11-28 | Phase 5 specifics from the user. (a) Every mission must be achievable but not trivial. `tests/test_missions.py` proves each one is achievable with SciPy, and shows that its starting settings do not already pass. (b) Each mission locks the controls it does not allow. (c) Scoring uses only the steady operating point after the spool-up has finished, with engineering criteria, and shows the score breakdown. (d) Every debrief quotes the attempt's numbers. (e) In Engine Diagnosis, the fault must be identifiable from the station table and T-s diagram alone. The faulty component is randomized for each engine, and a wrong guess gets a hint pointing to the right station data. (f) Each player's best score per mission is kept in `st.session_state`, and a mission-select screen shows completion status. (g) The Comparison Lab adds three presets and a one-line physical explanation of the biggest difference. (h) The Theory page groups every equation by component and includes the static TSFC identity. (i) The Validation page caches its results and shows the textbook case as pending. Section 8.5 now records the mission targets, and it corrects the physics in mission 1 (see the note there). |
| 5 | 2026-11-29 | Added the instructor's progress-review requests as Section 14 (merged from SPEC_ADDENDUM_LEVELS.md, which is deleted): three experience levels (Explorer, Pilot, Engineer) with their own navigation, content files, glossary and units; graphs that update live in the HTML/JS component; real-world engineering content (operating cost and CO₂, what it takes to build an engine, failure modes) in a sourced `realworld/` package; missions by level; and the matching tests. Phase 6 (documentation) was never run and moves to the end as Phase 11; Phases 7–11 are listed in 14.10. Sections 3, 8.1 and 10 now match. |
| 6 | 2026-11-29 | Phase 7 specifics from the user. (a) The first screen is the level picker. A direct link to a page without `?level=` opens it at the level that owns it (Engineer for the original pages), so old links keep working. The original main-menu test now picks Engineer first and makes the same checks. (b) Every page is registered on every run, and the sidebar menu lists only the current level's pages. Switching levels moves to the matching page (Free Play, Fly the Engine, Explore the Engine), or to the home page. (c) The levels share the Free Play bench. Explorer and Pilot show only their controls; the inputs they hide (and τ) run at the Section 4.2 defaults there, and the Engineer's own values are kept. (d) The live charts are drawn with Canvas in the engine component, because Plotly.js would add 4.8 MB to every rerun. Python sends the exact `run_cycle` state at every playback sample and the process paths at up to 60 keyframes; the browser only interpolates for display. The zoomable Plotly T-s and P-v diagrams stay below the component, in an expander. (e) The data recorder keeps a segment log per bench, so its 30 s history continues across throttle and setting changes. (f) Teaching text lives in `content/` (Markdown sections and `glossary.yaml`, read with PyYAML). Mission briefings and debriefs, built from computed numbers, stay in `game/`. (g) `realworld/data.py` starts in Phase 7 with the values the comparisons need. (h) The Pilot fuel price is adjustable, with a sourced default. (i) Explorer text is checked at Flesch–Kincaid grade 5.0 or below, per file and per glossary definition. Sections 2, 3, 14.2 and 14.6 now match. |
| 7 | 2026-11-30 | Added the user's design extension as Section 15, "Interactive engine, part pages and missions by level": every part of the engine view (inlet, compressor, combustor, turbine, nozzle, shaft, fuel line) is interactive, with hover readings, click-to-focus and keyboard-reachable part buttons, and clicks reach Python through a bidirectional component without a page reload; one part page per part and level, addressed by `?part=`; the Build the Engine mission in three levels; a mission-select screen and new missions for each level; look-and-feel and accessibility requirements; and the matching tests. Section 15 mainly extends Phase 8 (Explorer) and also touches Pilot and Engineer. Its must items come first. Section 14.10 now matches. |
| 8 | 2026-11-30 | Phase 8 specifics, must tier (Section 15 built into Phase 8, as planned with the user). (a) The engine view is a two-way custom component: `streamlit.components.v1.declare_component` with a hand-written static frontend in `ui/frontend/` (no npm, no build). It works on Streamlit 1.44 and later and on Community Cloud; components v2 does not exist on 1.44. Clicks reach Python through the widget's `on_change` with a once-only event number, and the frame stays alive across reruns. (b) Seven interactive parts, including a shaft bar and a fuel line drawn new. Hover shows live readings at the level's depth. A click zooms, dims the other parts and opens a summary with "Explore ... ->". Real Streamlit buttons for every part sit beside the drawing for the keyboard and screen readers. (c) One shared part page addressed by `?part=`. Previous/Next follow inlet -> compressor -> combustor -> turbine -> nozzle; the shaft and fuel line pages link back to the turbine and the combustor. (d) Section 14.3 is merged: Engine Tour becomes the interactive engine plus the Explorer part pages; the nine big ideas are taught on the part pages and in the missions (lesson 1: First Flight; 2: nozzle; 3: Follow the Air; 4, 5 and 9: fuel line; 6: turbine and shaft; 7: turbine; 8: inlet); Fuel Lab becomes the combustor demo and the fuel line page; there is one quiz question per part page, an Engine Expert badge for all seven, Read to me on Explorer part pages and missions, and the original guide character Breezy, a puff of air. (e) Demos never claim what the model does not show. The nozzle demo covers only the narrowing part, because the default nozzle pressure ratio of 3.8 is supersonic and the passage widens past the throat. The turbine's faster spin is the spool level of the operating schedule. The no-compressor push is `run_cycle(r_p = 1)` on the ground (zero). (f) Simple take-off model (14.1 rule 4) in `realworld/models.py`: F >= (T/W)min*m*g, with (T/W)min = 0.2229 (the lowest jet airliner at maximum take-off weight in the cited table) and an illustrative 14,000 kg jet. (g) Missions by level, each with its own select screen and progress in session state. Explorer: Build the Engine (three levels; drag with mouse or touch, tap-to-place, keyboard), Follow the Air, First Flight; stars only. Pilot: Takeoff, Hot Day and Cruise with the Engineer missions' scoring, plain briefings, hints and plain debriefs; Station Detective (readings checked by value against the live model). Engineer: Predict Then Verify, with T3, w_c, T5 or V6 from `thermo.components` at the displayed inputs, a 1 % tolerance, and three right answers to complete. (h) The should and could tiers are deferred. The recommended order is Phase 10's must items next. Sections 3, 14.3 and 14.8 now match. |
| 9 | 2026-12-01 | Added the instructor's second-review requests as Section 16. (1) A Combustor Lab on the Engineer combustor page: a sourced, labeled zone model (air split between the zones, zone equivalence ratios, a realistic primary-zone flame temperature, the liner pressure drop, lean blowout and rich limits) whose mixed-out exit is exactly run_cycle's T4; a continuously animated cross-section with air, fuel spray, recirculation, flame and dilution jets that responds to every control; lean and rich failure states; controls with quick lean and rich sweeps; explanations and common misconceptions. (2) A variable table (symbol, meaning, units, live value, input or result or constant) and a plain "what this means" under every Engineer part-page equation. (3) More readable part pages with one section order at every level. (4) T-s and P-v diagrams traced point to point along the process paths, with the old cycle as a ghost, a replay button, a speed control and reduced-motion support. 16.7 records model facts that shape the implementation: the efficiency drop acts through the fuel flow; the default cycle has no combustor pressure loss; the cold-air cp understates the hot gas, so the zone model must reconcile its flame temperatures with T4; a rich primary zone at high power is normal; a one-dimensional model cannot compute the pattern factor or residence time without a sourced correlation. Section 16 comes before every remaining should/could item and the remaining Phase 9 and 10 work; Phase 11 stays last. Sections 10 and 14.10 now match. |
| 10 | 2026-12-01 | Section 16 step C1, the Combustor Lab model. (a) Flame temperatures are chemical-equilibrium values: `tools/flame_equilibrium.py` minimizes Gibbs free energy (NASA RP-1311 method) over 14 product species with NASA TM-4513 polynomials, for the Jet A of NASA TP-2359 (liquid CH1.9067 at 298.15 K) in CEA dry air. It matches 14 NASA TP-2359 Jet A points within 0.7 K and Marzouk's (2023) CEARUN methane and hydrogen values within 2.2 K, so the complete-combustion fallback was not needed; the Gulder correlation was not used because its coefficients could not be verified. The app interpolates the generated table `realworld/flame_table.json` (phi 0.02-2.8, air 200-1300 K, 0.1-50 atm; gas-only equilibrium stops near phi 2.95, where there is less oxygen than carbon). (b) Sourced constants in `realworld/data.py` (Seitzman, Georgia Tech AE 4451, 2020): air split 20/60/20 % (primary at the low end of 20-40 % so the cycle's very lean idle stays lit), lean band phi_p 0.43-0.35 (efficiency falls across it with an illustrative smooth step; blowout at 0.35), pressure loss 5 %; NASA TP-2359's stoichiometric F/A 0.06824. (c) `analysis/combustor_lab.py`: fuel flow is the input, T4 is the closed-form inverse of the cycle's balance and `run_cycle` runs at it; zone temperatures are equilibrium values of the mixture admitted so far, blended downstream of the primary zone toward T4 by the air admitted, so the exit is exactly T4; the offset delta = T4 - T_eq is reported (+102 K cold air, -53 K two-gas at full throttle); the whole loss is taken across the liner (jets at sqrt(2 dP/rho3)); rich and smoke warnings are stoichiometric (phi_p > 1; phi >= 1 after the intermediate air). (d) A plain Combustor Lab section (controls, readings, warnings, T and P along the combustor) sits on the Engineer combustor page above the equations; C2 adds the animated cross-section. `reference/` is git-ignored for the textbook case. |
| 11 | 2026-12-01 | Section 16 step C2, the Combustor Lab cross-section (full version). (a) `ui/frontend/combustor.js` is a new kind of the two-way component: a meridional section of an annular combustor (after the parts in Seitzman's slide 4 figure: combustor pre-diffuser labeled apart from the engine inlet diffuser, outer and inner casings and annuli, snout and dome, swirler, fuel injector, igniter, primary, intermediate and dilution holes, wall-cooling slots, liner, turbine guide vanes) and a temperature-and-pressure chart below it. (b) It only plays model states: every control change sends 12 full `evaluate()` keyframes (0.8 s) and Go lean / Go rich send 40 (6 s); the labels show the nearest keyframe's values; an unchanged setting sends the same payload, so the drawing is not restarted. (c) Motion follows the model: particle speeds scale with m_dot/rho3 and continuity through the drawn passages, hole jets with sqrt(2 dP/rho3) (none at zero loss), spray density with fuel flow, unburned droplets with 1 - efficiency factor, the flame to the model's flame length, colored by its temperature profile; it lifts and breaks up in the lean band, is gone after flameout, and makes qualitative soot when the primary zone is rich (reaching the exit only with the smoke flag). Colors are the app's heat scale, labeled a temperature map; a Realistic look toggle shows a blue base and soot glow. Hover gives zone-average T and P. (d) Explanations below the drawing: the three zones (what, why, typical air share, live temperature, what goes wrong if undersized), the swirler and recirculation, the pre-diffuser, the injector (droplet evaporation times from Seitzman slide 12), dilution and the pattern factor (explained, not computed), why the turbine never sees the peak, and the misconceptions box. (e) Engineer Free Play's focused combustor offers "Open the Combustor Lab". The C1 Plotly profile chart is replaced by the drawing's own chart. |
| 12 | 2026-12-01 | Phase 10 step F1, failures (SPEC 14.7.4 and the 14.8 failure missions). (a) Blade-life meter: the sourced rule "a temperature increase of about 15 deg C reduces the creep life of a part by half" (TU Graz Aeroengine Safety, A. Rossmann; `realworld/blade_life.py`), applied to T4 with the blade cooling unchanged, shown as the life-use rate relative to running at the blade limit, with green/caution/red zones from Section 7; on Free Play (and the Engineer missions), Fly the Engine, Explore the Engine (the 14.3 blade-temperature meter) and the simulator. Fallback taken: a sourced rule of thumb instead of Larson-Miller, because no public superalloy blade data at service stress was found. (b) Failure Modes page at three depths: Engineer and Pilot get seven modes (overtemperature and creep, flameout, stall and surge, fuel starvation, bird strike and FOD, bearings and lubrication, icing) with what, causes, data signature, prevention and where the app shows it; Explorer gets four kid-safe ones. Stall, bearings and icing are explained only, and the page says why (no compressor map, oil system or ice model). (c) Failure Simulator (Pilot, Engineer) on its own bench (`ui.state.SIMULATOR`): bird strike (compressor efficiency to 0.69, the middle of Engine Diagnosis's fault range), a fuel-control fault (T4 to the blade limit + 150 K), flameout and fuel starvation (the engine shuts down); the engine view, live charts and warnings respond, and "What happened" quotes the model's numbers before and after. Compressor stall is not injected (no compressor map; fallback). (d) Pilot "What Went Wrong?": one of four failures (bird strike, overtemperature, turbine damage, nozzle damage) hidden in the standard engine, diagnosed from the station readings before and after, with hints and plain debriefs; each failure's station signature is unique (tested). (e) Engineer "Timed Failure Diagnosis" (card 8): Engine Diagnosis against the clock; guess points times a time factor (1 to 60 s, linear to 0.5 at 180 s); 50 passes. (f) Explorer "Don't Melt It": a fire-size lever (maximum T4) and the throttle; reach 45 kN with T4 at or below the blade limit (three stars at least 50 K below it); proven achievable and not passed at the start. (g) `ui/badges.py` keeps session badges (Cool-Headed Pilot for Don't Melt It). |
| 13 | 2026-12-01 | Section 16 step C3, readable part pages and equation variable tables (full version for the part pages; the Theory page keeps its equations without tables). (a) `ui/variables.py` registers every symbol of the 20 part-page equations (LaTeX, meaning, units, user input / model result / constant, a getter from the cycle result); each equation shows a Markdown table of its variables with live values at the current operating point. Inputs set by the throttle schedule (T4, the air flow) count as user inputs. `tests/test_equation_tables.py` plugs the table values back into every equation at four operating points (default; two-gas at 60 %; flight at 8 km with a combustor loss, shaft loss and diffuser loss; no fuel mass) and checks them against the model. (b) A "What this means for the engine" explanation per part (content/engineer/parts/*.md `meaning`), filled with the live values. (c) Readability: 1.06 rem text, 1.65 line height and a 72-character measure on part pages; a "Key idea" callout in all 21 part files; one order on every part page: what it does, key idea, equations and their variables (Engineer), what the numbers mean, limits. |
| 14 | 2026-12-01 | Section 16 step C4, diagrams drawn point to point (full version). The live T-s and P-v diagrams and the temperature and pressure lanes no longer blend the old cycle into the new one. On a setting change, the previous cycle stays as a faint ghost and the new steady cycle (the exact run_cycle state the playback ends on) is traced like a pen, process by process along the real process paths (0 to 2, 3, 4, 5, 6; the lanes station by station), with each state marker, label and ideal point appearing as the pen reaches it. Choice for the spool-up: the target cycle is traced once and the live operating states are hollow dots that move toward it during the spool-up, so nothing is redrawn or stretched every frame; when the engine settles the dots sit on the drawn states. "Replay drawing" and 0.5x/1x/2x buttons sit on each of the three panels; prefers-reduced-motion draws the cycle at once. A cycle signature kept in TC_KEEP means a rerun for another reason (a part focus, for example) does not restart the drawing. The Plotly diagrams in the expanders stay static snapshots. |
| 15 | 2026-12-01 | Phase 10 step B1, what it takes to build and the Budget Engine (SPEC 14.7.2, 14.7.3 and the 14.8 budget missions). (a) Exploded view: a toggle on Explore the Engine, Fly the Engine and Free Play slides the engine's five sections apart along the axis (the shaft stays whole); every part stays clickable (hit tests and highlights follow the offsets). With it on, a "What else a real engine needs" panel lists bearings and lubrication, fuel pumps and nozzles, ignition, the starter, sensors and the FADEC at the level's depth (fallback: a list rather than clickable callouts). (b) "How it's built" on every part page at three depths (materials and why, how it is made); sourced figures: GE's 3D-printed LEAP fuel nozzle tip (more than 20 parts to one, 25 % lighter, five times as durable; manufacturer claims) and the blade share of an industrial gas turbine's cost (about 30 %, Thunder Said Energy; aero-engine part costs are not public, so the app says so). (c) Budget Engine page (Engineer full, Pilot simplified): blade technology (4 levels: blade limits 1300, 1500, 1650, 1750 K; the engine runs 50 K below), compressor and turbine quality (3 levels of eta_c, eta_t), compressor stages (4 to 10, r_p = 1.3^stages), each with an illustrative relative cost index (real costs are not public); thrust, TSFC and fuel cost per hour come from run_cycle and the sourced fuel price; Engineer gets a tradeoff chart of every combination. (d) Missions, each with exactly one passing combination (enumerated in tests/test_budget.py) and a failing cheapest start: Engineer card 9 (at least 45 kN, at most US$ 5,100 per hour, cost at most 9.5), Pilot "Budget Engine" (at least 44 kN within 9.0), Explorer "Pick Your Parts" (three blade choices: at least 40 kN within 9 coins). |
| 16 | 2026-12-01 | Phase 10 step R1, cost and CO2 at three depths, Fuel for the Trip and badges (SPEC 14.3, 14.7.1, 14.8; full version). (a) Explorer: a "fuel, money and CO2" counter on Explore the Engine (buckets, dollars and kilograms of CO2 per hour, the CO2 compared with the sourced car mass). Pilot: per-hour metrics (Phase 7) plus a trip-length slider with fuel, cost and CO2 per trip. Engineer: an operating-cost section on Free Play with the adjustable fuel price (its source and date), cost per hour, cost per kN of thrust per hour (TSFC x price per kg, which shows how TSFC drives operating cost), CO2 per hour and per trip. (b) Fuel for the Trip (the 14.3 Flight Adventure): take off, cruise, land with one power lever; each phase is the model's thrust and fuel flow (cruise at 11 km and 250 m/s with density-scaled air); take-off needs the Rev 8 rule, cruise needs weight/(L/D) with the sourced airliner L/D of 17.7 (Wikipedia, Boeing 747); the illustrative small jet, tank (1250 kg) and phase times are labeled; stars by fuel left; achievable (80, 75, 0 % arrives with 13 %) and not passed at the start (idle cannot take off; full power runs dry). (c) Badges (session only): Engine Builder, Fuel Expert, Cool-Headed Pilot and Engine Expert, shown on the Explorer mission screen. |
| 17 | 2026-12-01 | Phase 9 completion, Pilot learn panels (SPEC 14.4; full version). Fly the Engine gets four "Why?" expanders under its results (thrust and the throttle, thin air, what efficiency means, fuel cost), each quoting the model's live numbers, and "The recipe every jet engine follows (the Brayton cycle)": squeeze, heat, expand, release, with this engine's station values. The thin-air explanation states the model's own behavior: Fly the Engine feeds a fixed air mass flow (the SPEC 4.2 default), so its thrust does not fall with altitude, while a real engine (and Engineer Free Play with density-scaled air flow) loses thrust in thin air; the ISA density ratio is quoted live. |
| 18 | 2026-12-01 | Phase 11, documentation. THEORY.md is the study guide SPEC 12 asks for: the model in one page with the default engine's numbers, each component's equation, meaning, assumption and code location, performance and entropy, the static TSFC identity with its three explanations (minimum in T4, hot day, altitude) quoted from the investigations, the validation summary, the parameter trends, and chapters on the Combustor Lab (including the plain-language delta), failures, the Budget Engine, costs and the point-to-point diagrams, ending with likely demo questions. The README describes every feature, the screenshot checklist for the report and the new tools; missing docstrings were added; `tools/export_code_pdf.py` builds the source PDF (134 files). The textbook case (SPEC 6.7) still waits for the book's numbers. |
| 19 | 2026-12-06 | Final round, task 1: the textbook case (Section 6 item 7) is entered. The source is Borgnakke & Sonntag, *Fundamentals of Thermodynamics*, 10th ed., Example 10.5: the ideal static jet-propulsion cycle (compressor inlet 100 kPa and 288.2 K, r_p 10, T4 1373.2 K, nozzle back to 100 kPa; cp 1.004, k 1.4, no fuel mass). Book states 1-5 are model stations 2-6 (state 1 is also station 0). `TextbookCase` gained optional `expected_P`, `expected_w_c` and `book_states` fields and the `NOT_APPLICABLE` propulsive-efficiency marker, which this example uses because it gives no propulsive efficiency. T3, T5, T6, P5, w_c and V6 agree within 0.13 % (largest P5); the tolerance is 0.5 % because the book carries rounded values from state to state (its T2 = 556.8 K against 556.4 K for k = 1.4) and uses cp = 1.004 against the model's 1.005. No physics changed. The test is no longer skipped, the report is regenerated, and the Validation page opens the comparison by default. |
| 20 | 2026-12-06 | Final round, task 2: Fly the Engine (Pilot) now scales its air flow with the ambient density, so thrust falls with altitude, as in the Cruise mission and in Free Play with its density option on. It reuses the cycle's existing `scale_mass_flow_with_density` input (`thermo.atmosphere.density_scaled_mass_flow`, m_dot = m_dot_design * rho0/rho_SL with the ambient static density) through `ui.learn.fly_design`; thermo/ is unchanged. The page shows the actual air flow next to the design value, and the "thin air" panel says thrust falls as you climb. Only this page changed: the other Pilot pages and missions keep their engines. This replaces the fixed-flow statement of Rev 17. |
| 21 | 2026-12-06 | Final round, task 3: the point-to-point drawing of the T-s and P-v diagrams (Section 16.5), frontend only. Causes found in headless Edge on Streamlit 1.67 and 1.44: (a) after a design change the T-s, P-v and through-the-engine axes were blended from the old envelope to the new one over 0.6 s while the pen drew, so the ghost and the new path stretched (11-13 rescales per drawing) and the ghost was clipped; (b) the hollow live dots were blended from the previous payload, so they glided to the new states before the pen reached them; (c) each process had a fifth of the time whatever its length, so on a test stand the zero-length diffuser left the first 0.5 s blank; (d) the drawing lived only in the component frame, so a page or level switch redrew an unchanged cycle from zero; (e) no wait after rapid changes; (f) reduced-motion settings always drew at once. Now (`ui/frontend/live_charts.js`): the axes are fixed when the pen starts to fit the last finished cycle and the new one (kept across throttle changes while both fit), never animated; each process's time share follows its on-screen length (T-s and P-v together), and the pen advances by arc length; the pen starts 250 ms after the last new cycle; the cycle signature is a hash of the path data, and a finished drawing is kept in sessionStorage so an unchanged cycle is not redrawn after a page or level switch; live dots use the unblended playback state and show only while it moves toward the target; an "Animate drawing" toggle beside Replay overrides reduced motion. `tests/test_browser_trace.py` drives every scenario in headless Edge or Chrome and checks the four drawing rules (progress rises steadily to 1, drawn length only grows, axes fixed during a drawing, no complete new cycle before progress 1). |
| 22 | 2026-12-19 | Added Section 17 after the instructor's review of the submitted app: (a) Build the Engine fixes (Level 1 becomes a shape sorter that cannot be got wrong; in Level 2 the fuel line and the shaft each get one dedicated spot); (b) Test Flight, a 3D flight sandbox that flies an engine the user built, using `run_cycle` performance tables, a sourced illustrative aircraft model and a vendored Three.js. Departures from the request are in 17.9. Sections 13 (item 4) and 15.4 are annotated. The `final-submission` tag does not move. |
| 23 | 2026-12-19 | Step F0, Build the Engine fixes (17.2). `game/build_engine.py` holds the rule: `spots(level)`, `fits(level, spot, piece)` and `fitting()`, sent to the board as each slot's `accepts` and applied again to what comes back. Level 1: five silhouettes with matching outlines (`ui/pictures.py`, Okabe-Ito colors plus the names), a glide back and a nudge for a wrong spot, an automatic start with the fifth part, always three stars. Level 2: one fuel spot over the combustor slot and one shaft spot on the center line from compressor to turbine, each taking only its own connector. Level 3 is unchanged. The code PDF and its test leave out git-ignored local folders and `vendor/`. |
| 24 | 2026-12-19 | Step F1, the Test Flight models (17.4, 17.5). `analysis/flight_table.py`: tables of f and V6² over power, altitude (0-11 km; per-kilogram values are constant above) and speed (even in V², to 300 m/s), refined from 2,268 points until the measured error is under 0.4 %; typical engines reach 0.03-0.3 %. `realworld/aircraft.py`: the 14,000 kg illustrative jet of First Flight with sourced polar, lift curve, wing loading, fuel fraction and friction, and a 5,000 ft runway. `realworld/flight_model.py` is the Python reference and `ui/frontend/flight_physics.js` its twin at 60 steps/s. Choices: the stick asks for a load factor and the aircraft holds its path when it is centered; the transonic drag rise (should tier) is in, with the Korn equation and Lock's law; extra drag above Mach 0.85 keeps a dive inside the model. The warnings come from the interpolated state with `run_cycle`'s own thresholds, not from a stored flag table. |
| 25 | 2026-12-19 | Step F2, the Test Flight world (17.6), at every level, flying the standard engine with one or two engines and three fuel loads. The setting is an original desert test range at golden hour. Three.js r170 is vendored with its license and a pinned hash. Added to the request: touch controls with a brake, full screen, an Invert pitch button, a frame-rate reading and automatic lower resolution below 45 fps. The flight pauses when the window loses the keyboard. The strip of numbers under the view is temporary: the engine picker and the HUD are step F3. |
| 26 | 2026-12-19 | Step F3, engine picker and HUD (17.3, 17.7). The picker offers the 17.3 engines plus Explorer's Pick Your Parts engine. A takeoff check flies a full-throttle takeoff with the flight's own equations before the start; "can't take off" is reported with its reason and what would help. An engine without static thrust cannot start its roll, so its table is not refined and the 0.5 % requirement does not apply to it; every engine with static thrust that was tried meets it. The low-fuel warning means less than 5 minutes left at the present fuel flow (a chosen value). Explorer reads push in average new cars, fuel in buckets per minute, and heat against everyday things. The student confirmed the F2 handling (kept unchanged) and about 120 fps. |
| 27 | 2026-12-19 | Step F4, Test Flight missions (17.8). `game/flight_missions.py` judges a 1 Hz flight log sent by the browser; `game/flight_pilots.py` holds the scripted pilots that find the best climb and cruise and prove each mission achievable; `ui/flight_missions.py` has the choice, the debrief and the cards on the three Missions pages. The landing mission was built for all levels. Choices are in 17.9, items 6-11. |
| 28 | 2026-12-19 | Added the instructor's "level up" request as Section 18, the K.B. Aerospace redesign: brand and design tokens, an app shell in place of Streamlit's own navigation, a 3D hangar home screen, one current engine for all levels, and a new aircraft. Physics, features, missions and content are unchanged. It replaces the look in 8 and 8.1, the sidebar switcher and the hidden-control rule for engine values in 14.2, the picker's separate choice in 17.3 and the low-poly aircraft in 17.6. |
| 29 | 2026-12-19 | Section 18 step 1 (approved by the student, with the level selector in the top bar): brand assets, tokens, app shell, current engine, aircraft, hangar, Engine Lab and Engineer Free Play. Two additions from the student: the traced logo is used only where it matches the original at full size, and Explorer gets the note and the large reset button of 18.4. |
| 30 | 2026-12-19 | Section 18 step 2: every page at every level uses the shared layout (`ui/layout.py`: card grids, panels, status chips; `ui/shell.py`: main area plus side panel), and Test Flight flies the aircraft of 18.6. The station labels of the T-s and P-v diagrams always lie inside the chart; before, the "4" at the top could be cut off. Choices are in 18.9, items 4-9. |

---

## 1. Project context

This is a course project for AME 310 (Engineering Thermodynamics) at USC, Fall 2026. The instructor has approved a **turbojet engine test cell simulator**, built as a combination of steady-state steady-flow (SSSF) devices: diffuser/inlet → compressor → combustor → turbine → nozzle.

The assignment requires an interactive Python application that functions as a **virtual thermodynamics laboratory** with a game-like interface. The grading weights are:

| Component | Weight |
|---|---|
| Thermodynamic theory and governing principles | 20% |
| Numerical model, validation, and accuracy | 25% |
| Interactive interface, animations, and visualization | 20% |
| Investigations and physical interpretation | 20% |
| Report and presentation | 15% |

**Design principle from the assignment:** "The thermodynamic simulation is the engine, the interactive interface is the laboratory, and the missions are the game." The application must never sacrifice numerical accuracy for visual effects or game mechanics. Performance scores must be based on engineering criteria, not arbitrary game points.

### Hard requirements from the assignment
- Python only. Recommended: NumPy, SciPy, Matplotlib/Plotly, Streamlit.
- **The thermodynamic model must be developed separately from the GUI** (separate modules).
- Main menu, equipment operation controls, Mission Mode, Free-Play Mode, Comparison Mode (≥ 2 cases), Performance Feedback with warning indicators.
- Required SSSF visualizations: interactive system diagram, inlet/outlet conditions for each device, mass flow and energy transfer calculations, individual component performance, overall system performance, comparison of operating conditions.
- Modeling assumptions must be clearly stated in the app and the code.
- Quantitative mass and energy conservation validation.
- At least five investigations with graphs showing multiple parameter variations.
- Complete, well-commented source code.

---

## 2. Tech stack

- Python 3.10+. Develop and deploy on the same version, and record it in the README (Section 13).
- `numpy`, `scipy`, `plotly`, `matplotlib` (for report-quality static figures), `streamlit`, `pandas`, `pyyaml` (reads `content/glossary.yaml`, Rev 6), `pytest`
- `requirements.txt`: one package per line, each with a pinned minimum version, listing every non-standard-library package the app imports. Streamlit Community Cloud installs this file.
- `requirements-dev.txt`: starts with `-r requirements.txt`, then adds `pytest` and any other dev-only tools (such as the PDF libraries used by `tools/export_code_pdf.py`).
- Check the installed Streamlit version before using newer APIs (e.g., `st.fragment(run_every=...)`). If an API is unavailable, use a working fallback and note it in the README.

---

## 3. Project structure

```
turbojet_lab/
├── SPEC.md                  # this file
├── CLAUDE.md                # short pointer to SPEC.md + phase progress log
├── README.md                # how to install and run; Python version; app and GitHub links; feature overview
├── THEORY.md                # plain-language walkthrough of every equation and where it lives in code
├── app.py                   # Streamlit entry point: level picker, per-level navigation (Section 14.2)
├── requirements.txt         # runtime packages only (what Streamlit Community Cloud installs)
├── requirements-dev.txt     # -r requirements.txt + pytest and other dev-only tools
├── thermo/                  # PHYSICS ONLY — must never import streamlit or plotly
│   ├── __init__.py
│   ├── constants.py         # gas properties, fuel properties, limits, defaults
│   ├── atmosphere.py        # ISA standard atmosphere
│   ├── gas.py               # ideal-gas relations, isentropic relations, entropy
│   ├── components.py        # diffuser, compressor, combustor, turbine, nozzle functions
│   ├── engine.py            # run_cycle(): chains components, returns full result object
│   ├── performance.py       # thrust, TSFC, efficiencies, energy/mass balance residuals
│   ├── dynamics.py          # quasi-steady spool-up time simulation
│   └── checks.py            # operating-limit and physical-validity warnings
├── game/
│   ├── missions.py          # mission definitions, success criteria, scoring, SciPy optimum solvers
│   ├── diagnosis.py         # Engine Diagnosis: random faults, worked station values, hints
│   ├── scoring.py           # engineering-based performance feedback
│   ├── build_engine.py      # Build the Engine arrangement checker (Section 15.4, Rev 8)
│   ├── explorer_missions.py # Follow the Air, First Flight
│   ├── station_detective.py # Pilot Station Detective
│   └── predict.py           # Engineer Predict Then Verify
├── ui/                      # all UI code except the entry point
│   ├── pages/               # Free Play, Missions, Comparison, Theory & Assumptions, Validation, plus the
│   │                        #   Explorer and Pilot pages and the shared Glossary (Section 14)
│   │                        #   (registered from app.py with st.navigation / st.Page)
│   ├── engine_diagram.py    # animated engine cross-section: payload builder for the HTML/JS component
│   ├── tc_component.py      # the two-way component (declare_component; Section 15.2, Rev 8)
│   ├── frontend/            # its static page: index.html, bridge.js, host.js, combustor.js (Combustor Lab,
│   │                        #   Rev 11), engine_diagram.js (drawing,
│   │                        #   animation, gauges, clickable parts), live_charts.js, slots.js (drag and
│   │                        #   drop), component_common.js
│   ├── parts.py, part_view.py, part_demos.py   # the seven parts, the part pages and their demos
│   ├── level_missions.py, explorer_missions.py, pilot_missions.py, predict_view.py   # missions by level
│   ├── equations.py         # every governing equation (Theory page and Engineer part pages)
│   ├── variables.py         # each equation's variables with live values (Rev 13)
│   ├── combustor_lab.py     # the Combustor Lab section of the Engineer combustor page (Rev 10)
│   ├── guide.py, pictures.py   # the Explorer guide Breezy and the piece pictures (inline SVG)
│   ├── levels.py            # the three levels: pages, controls, level_design() (Section 14.2)
│   ├── content.py           # reads content/ and renders glossary tooltips
│   ├── units.py             # units, vocabulary and everyday comparisons per level
│   ├── live_data.py         # performance maps, operating line and chart axes for the live charts
│   ├── recorder.py          # data-recorder log behind the live strip charts
│   └── plots.py             # T-s, P-v, gauges, Sankey, station table
├── content/                 # teaching text by level (Section 14.2): explorer/, pilot/, engineer/*.md, glossary.yaml
├── realworld/               # real-world data with sources (data.py) and labeled empirical models (Section 14.7)
│   ├── data.py              # every real-world value with units, source, year and an approximate flag
│   ├── models.py            # labeled rules of thumb (the simple take-off model, Rev 8)
│   ├── blade_life.py        # creep-life rule of thumb (Rev 12)
│   ├── budget.py            # Budget Engine choices, illustrative cost index (Rev 15)
│   ├── combustor_zones.py   # Combustor Lab: air split, lean limit, pressure loss (Rev 10)
│   ├── flame_table.py       # loads and interpolates flame_table.json (equilibrium flame temperatures, Rev 10)
│   └── flame_table.json     # generated by tools/flame_equilibrium.py
├── analysis/
│   ├── validation.py        # runs all validation checks; offline run writes results/validation_report.md
│   ├── investigations.py    # parameter sweeps; offline run writes PNG + CSV to results/
│   └── combustor_lab.py     # the Combustor Lab zone model, tied exactly to run_cycle (Rev 10)
├── results/                 # generated figures, CSVs, validation report (committed)
├── tools/
│   ├── export_code_pdf.py   # builds submission/source_code.pdf
│   └── flame_equilibrium.py # offline: equilibrium flame temperatures -> realworld/flame_table.json (Rev 10)
├── submission/              # source_code.pdf for the instructor (generated)
└── tests/
    ├── test_components.py
    ├── test_engine.py
    ├── test_conservation.py
    ├── test_analytical.py
    ├── test_submission.py   # enforces the Section 13 rules
    ├── test_pages.py        # Comparison Lab, Theory and Validation pages
    └── test_missions.py
```

Streamlit only auto-discovers a `pages/` folder that sits next to the entry script. Because `app.py` is at the root and the pages live in `ui/pages/`, `app.py` registers them explicitly with `st.navigation` and `st.Page`.

---

## 4. Thermodynamic model

### 4.1 Modeling assumptions (display these in the app's "Theory & Assumptions" page and in docstrings)
1. Steady-state, steady-flow operation of every component (SSSF).
2. Air and combustion products are ideal gases.
3. **Default: cold-air-standard** — constant specific heats, cp = 1.005 kJ/kg·K, k = 1.4, R = 0.287 kJ/kg·K throughout.
4. **Optional "two-gas" model** (toggle): cold section uses air properties above; hot section (combustor exit through nozzle) uses cp = 1.148 kJ/kg·K, k = 1.333, R = 0.287 kJ/kg·K.
5. Kinetic energy is negligible at compressor inlet/exit, combustor, and turbine exit; it is only significant at the engine inlet (flight speed) and nozzle exit.
6. Potential energy changes are negligible.
7. All components except the combustor are adiabatic. Combustion is modeled as heat addition from fuel with lower heating value LHV and combustion efficiency η_b.
8. Combustor has an optional fractional total-pressure loss (default 0).
9. Turbine power exactly drives the compressor, with mechanical efficiency η_m (default 1.0).
10. Nozzle expands the flow fully to ambient pressure (ideally expanded; no pressure thrust).
11. Fuel mass addition is included by default (flag `include_fuel_mass`); it is turned off when reproducing textbook ideal-cycle examples.
12. Ambient conditions from the International Standard Atmosphere.

### 4.2 Inputs (one dataclass `EngineInputs` with units in field comments)
| Parameter | Symbol | Default | Range |
|---|---|---|---|
| Altitude | h | 0 m | 0–20,000 m |
| Ambient temperature offset (hot/cold day) | ΔT_amb | 0 K | −30 to +30 K |
| Flight speed | V0 | 0 m/s | 0–300 m/s |
| Air mass flow rate | ṁ_a | 50 kg/s | 5–200 kg/s |
| Compressor pressure ratio | r_p | 12 | 2–40 |
| Turbine inlet temperature | T4 | 1400 K | 800–2000 K |
| Diffuser isentropic efficiency | η_d | 0.95 | 0.7–1.0 |
| Compressor isentropic efficiency | η_c | 0.85 | 0.6–1.0 |
| Combustion efficiency | η_b | 0.99 | 0.8–1.0 |
| Combustor pressure loss fraction | ΔP_b/P3 | 0.0 | 0–0.1 |
| Turbine isentropic efficiency | η_t | 0.88 | 0.6–1.0 |
| Mechanical efficiency | η_m | 1.0 | 0.9–1.0 |
| Nozzle efficiency | η_n | 0.95 | 0.7–1.0 |
| Fuel LHV | LHV | 43,000 kJ/kg (Jet-A) | — |
| Gas model | — | "cold_air" | "cold_air" / "two_gas" |
| Include fuel mass | — | True | bool |

### 4.3 Standard atmosphere (`atmosphere.py`)
- Troposphere (0–11,000 m): T = 288.15 − 0.0065·h [K]; P = 101.325·(T/288.15)^5.2559 [kPa]
- Lower stratosphere (11,000–20,000 m): T = 216.65 K; P = 22.632·exp(−(h − 11000)/6341.6) [kPa]
- Apply ΔT_amb to temperature only.

### 4.4 Station numbering
0 = ambient freestream, 2 = compressor inlet (diffuser exit), 3 = compressor exit, 4 = turbine inlet, 5 = turbine exit / nozzle inlet, 6 = nozzle exit.

### 4.5 Component equations (temperatures in K, pressures in kPa, energy in kJ/kg, velocities in m/s; convert V²/2 from J/kg to kJ/kg by dividing by 1000 — be meticulous about this)

**Diffuser (0 → 2):** decelerates flow to negligible velocity.
- T2 = T0 + V0²/(2·cp·1000)
- T2s = T0 + η_d·(T2 − T0)
- P2 = P0·(T2s/T0)^(k/(k−1))
- At V0 = 0: T2 = T0, P2 = P0.

**Compressor (2 → 3):**
- P3 = r_p·P2
- T3s = T2·r_p^((k−1)/k)
- T3 = T2 + (T3s − T2)/η_c
- w_c = cp_c·(T3 − T2)  [kJ per kg air]

**Combustor (3 → 4):**
- P4 = P3·(1 − ΔP_b/P3)
- With fuel mass: energy balance ṁ_a·cp_c·T3 + ṁ_f·η_b·LHV = (ṁ_a + ṁ_f)·cp_h·T4 → f = ṁ_f/ṁ_a = (cp_h·T4 − cp_c·T3)/(η_b·LHV − cp_h·T4)
- Without fuel mass: f = cp·(T4 − T3)/(η_b·LHV), and the turbine/nozzle mass flow equals ṁ_a.
- q_in = cp_h·T4·(1+f) − cp_c·T3  (per kg air; reduces to cp(T4−T3) in the no-fuel-mass cold-air case)
- Define the combustor energy balance so the whole-engine energy balance (Section 6) closes to machine precision for both gas models.

**Turbine (4 → 5):** drives the compressor.
- (1 + f)·cp_h·(T4 − T5)·η_m = w_c   → T5 = T4 − w_c/((1+f)·cp_h·η_m)
- T5s = T4 − (T4 − T5)/η_t
- P5 = P4·(T5s/T4)^(k_h/(k_h−1))

**Nozzle (5 → 6):** expands to ambient.
- If P5 ≤ P0: the engine cannot produce thrust → flag invalid operating condition (Section 7), set V6 = 0, do not crash.
- T6s = T5·(P0/P5)^((k_h−1)/k_h)
- T6 = T5 − η_n·(T5 − T6s)
- V6 = sqrt(2·cp_h·1000·(T5 − T6))
- P6 = P0

### 4.6 Performance (`performance.py`)
- Thrust: F = ṁ_a·[(1 + f)·V6 − V0]  [N]
- Specific thrust: F/ṁ_a  [N·s/kg]
- Fuel flow: ṁ_f = f·ṁ_a  [kg/s]
- TSFC = ṁ_f/F  [report in kg/(N·h) and g/(kN·s)]
- Compressor power, turbine power [kW]
- Heat input rate Q̇_in = ṁ_f·η_b·LHV  [kW]
- Kinetic-energy power gain: ΔKĖ = ½[(ṁ_a + ṁ_f)·V6² − ṁ_a·V0²]  [kW]
- Thermal efficiency: η_th = ΔKĖ/(ṁ_f·LHV)
- Propulsive efficiency: η_p = F·V0/ΔKĖ — **undefined at V0 = 0; display "N/A (static test)"**, never divide by zero
- Overall efficiency: η_o = F·V0/(ṁ_f·LHV)

### 4.7 Entropy and diagrams (`gas.py`)
- Entropy relative to ambient: s − s0 = cp·ln(T/T0) − R·ln(P/P0)  [kJ/kg·K]
- Entropy generation for each adiabatic component (diffuser, compressor, turbine, nozzle) must be ≥ 0 (within 1e-12). Negative → physically invalid warning. Skip the combustor (heat addition).
- For diagrams, generate **intermediate points along each process**, not straight lines between stations:
  - Compressor, turbine, diffuser, nozzle: interpolate pressure geometrically between endpoints and use a polytropic path consistent with the endpoint states.
  - Combustor: constant-pressure (or linear pressure drop) heating path.
  - Also draw the ideal isentropic comparison points (3s, 5s, 6s) as hollow markers.
- Provide T-s and P-v data (v = R·T/P).

### 4.8 Result object
`run_cycle(inputs) -> CycleResult` returns a dataclass containing: every station's T, P, s, v, velocity (where relevant), mass flow; f; all component works/heats; all performance metrics; process-path arrays for diagrams; energy and mass balance residuals; list of warnings. It must be a pure function with no side effects.

---

## 5. Transient spool-up (game realism, `dynamics.py`)

The cycle itself is steady (SSSF). For game feel, add a **quasi-steady** throttle response, and clearly label it as such in the UI and THEORY.md:

- Throttle 0–100% maps linearly to commanded T4 between T4_idle = 900 K and the user's max T4 setting.
- Actual T4 follows the command with a first-order lag: dT4/dt = (T4_cmd − T4)/τ, τ = 2.0 s (adjustable 0.5–5 s).
- Air mass flow scales with spool: ṁ_a(t) = ṁ_a,design·(0.4 + 0.6·(T4 − T4_idle)/(T4_max − T4_idle)), clipped to [0.4, 1.0]·design.
- At each time step, call `run_cycle` with the current T4 and ṁ_a (quasi-steady assumption).
- Integrate with `scipy.integrate.solve_ivp` (RK45) for scripted runs and for each spool-up shown in the UI (Rev 3: computed once per throttle change, then played back in the browser). Provide a fixed-step stepping function; it is also used in the solver-stability check.
- Numerical stability check: show that time histories agree to < 0.1% when the time step / tolerance is halved (include in validation report).

---

## 6. Validation (`analysis/validation.py`, `tests/`) — this is 25% of the grade

All checks must be automated tests **and** written to `results/validation_report.md` with numbers in tables. The report is written by the offline command `python -m analysis.validation`, and the result is committed. The app's Validation page runs the same checks in memory and never writes files (Section 13).

1. **Mass conservation:** ṁ_out − (ṁ_a + ṁ_f) = 0 to machine precision, for ≥ 200 random valid input sets.
2. **Whole-engine energy balance:** ṁ_a·(cp_c·T0 + V0²/2000) + ṁ_f·η_b·LHV = (ṁ_a + ṁ_f)·(cp_h·T6 + V6²/2000). Report the relative residual (expect ~1e-12) over ≥ 200 random input sets.
3. **Component energy balances:** each component's inlet enthalpy + work/heat = outlet enthalpy; turbine power = compressor power / η_m.
4. **Second law:** s_gen ≥ 0 for every adiabatic component across random inputs; s_gen = 0 exactly when that component's efficiency = 1.
5. **Analytical: ideal Brayton efficiency.** With all efficiencies = 1, V0 = 0, cold-air, no fuel mass: η_th must equal 1 − 1/r_p^((k−1)/k).
6. **Analytical: optimal pressure ratio.** Same ideal static conditions: specific thrust is maximized at r_p,opt = (T4/T2)^(k/(2(k−1))). Find the numerical optimum with `scipy.optimize.minimize_scalar` and compare.
7. **Textbook reference case.** Reproduce the ideal air-standard jet-propulsion cycle example from Borgnakke & Sonntag, *Fundamentals of Thermodynamics*, 10th ed. (Rev 2). The student enters the inputs and expected outputs in `analysis/textbook_case.py` (`TEXTBOOK_CASE`), along with the book's propulsive-efficiency definition: W_P/Q_in is compared with η_o, and W_P/ΔKE with η_p. Until that is done, the check is reported as SKIPPED and its test is skipped with a TODO. **Never invent textbook numbers.** (Rev 19: entered from Example 10.5; the check passes.) The template below records what is needed:
   ```
   TEXTBOOK REFERENCE CASE (user fills in from the textbook)
   Edition / example number: ______
   Inputs: ambient P = ____ kPa, ambient T = ____ K, flight speed = ____ m/s,
           pressure ratio = ____, turbine inlet T = ____ K, air mass flow = ____ kg/s
   Expected outputs: T at each state = ____, exit velocity = ____ m/s,
           propulsive power = ____ kW, propulsive efficiency = ____ %
   ```
8. **Limiting behavior:** thrust → 0 as T4 approaches the temperature where turbine work just balances compressor work; higher η values never reduce thrust; higher altitude reduces thrust at fixed ṁ settings.
9. **Spool-up solver stability** (Section 5).

Also tested (Rev 2): the **static-test TSFC identity** TSFC = ṁ_f/F = V6/(2·η_th·LHV) at V0 = 0, with LHV in J/kg. It is exact, because F = ṁ_e·V6 and η_th = ½·ṁ_e·V6²/(ṁ_f·LHV), where ṁ_e is the exit mass flow. `tests/test_analytical.py` checks it over random static inputs for every gas-model and fuel-mass combination.

The UI must have a "Validation" page that runs these checks live and shows pass/fail with residual values.

---

## 7. Warnings and operating limits (`thermo/checks.py`)

Return structured warnings (severity: info / caution / critical, message, affected station). Display them as colored indicators in the UI.

| Condition | Severity |
|---|---|
| T4 > turbine blade limit (default 1650 K, adjustable) | critical — "Turbine overtemperature" |
| T4 within 50 K of limit | caution |
| T3 > 900 K (compressor discharge limit) | caution |
| f > 0.068 (approximately stoichiometric for Jet-A) | critical — physically invalid |
| P5 ≤ P0 (no nozzle pressure ratio → no thrust) | critical — physically invalid |
| T4 ≤ T3 (combustor would need to remove heat) | critical — physically invalid |
| Any s_gen < 0 | critical — second-law violation (should never happen; indicates a bug) |
| Negative thrust | caution — "Engine is producing drag" |

---

## 8. User interface (Streamlit, `ui/`)

Overall look: a dark "engine test cell control room" theme — think instrument panel, not a homework form. Use a consistent color scale for temperature everywhere (blue = cold → orange → white-hot).

### 8.1 Main menu (`app.py` at the repo root)
The app starts with `streamlit run app.py` from the repo root (Section 13). Title screen with the project name, a short description, and large buttons/cards for: **Free Play**, **Missions**, **Comparison Lab**, **Theory & Assumptions**, **Validation**. Sidebar navigation also available. *(Rev 5: the app now opens with the level picker of Section 14.2; this menu is the Engineer level's home. Rev 28: the home screen is now the hangar of 18.5, and the top bar of 18.3 replaces the sidebar.)*

### 8.2 Shared engine view (used by Free Play and Missions)
- **Animated engine cross-section** (`engine_diagram.py`): a side view of a turbojet (inlet cone, compressor stages, combustor cans, turbine stages, nozzle) drawn with SVG or HTML Canvas in an HTML component (`st.iframe`, or `streamlit.components.v1.html` on older Streamlit). Rev 3 adds the specifics in the revision history: a technical-illustration cutaway, a converging-diverging nozzle, and no shock diamonds. All animation runs client-side. Each section is colored by its local temperature. Animated flow particles move through the engine with speed proportional to local velocity, density increasing through the compressor. Rotating blades spin at a rate proportional to spool level. A flame glow in the combustor scales with fuel flow. An exhaust plume length scales with V6. Station labels 0, 2, 3, 4, 5, 6 are clickable or hoverable to show station properties.
- **Gauges** (drawn inside the engine component so they follow the spool-up playback, Rev 3): thrust, T4 (with red zone above the blade limit), fuel flow, compressor pressure ratio, TSFC.
- **Station property table:** T, P, s, v, V, ṁ at every station.
- **Component performance table:** work/heat, power, isentropic efficiency, s_gen for each device.
- **Energy flow Sankey diagram:** fuel chemical energy → heat added → compressor work recirculation / turbine work → kinetic energy of jet → heat rejected in exhaust. The flows close by the whole-engine energy balance: fuel = jet kinetic-energy gain + exhaust heat (m_e·h6 − m_a·h0) + combustion loss + shaft loss.
- **T-s diagram and P-v diagram** with process paths, station labels, and ideal (s) points.
- **Warning panel** with severity-colored indicators.

### 8.3 Equipment controls
Throttle slider, START ENGINE / SHUTDOWN / RESET buttons, pause/resume for the spool-up simulation (console buttons that freeze the playback clock, Rev 3), and an "Advanced" expander for component efficiencies, combustor loss, gas model, LHV, blade temperature limit and the spool time constant τ. Flight condition controls: altitude, flight speed, hot/cold day offset. Every change must be reflected immediately in the diagram, gauges, and plots.

### 8.4 Free-Play mode
All controls unlocked. A **"Run time history"** button runs a scripted throttle sequence (idle → max → cruise) and shows thrust, T4, ṁ_f, and ṁ_a versus time. The same run also plays on the engine (Rev 3). A **"Save as case"** button stores the current setup for the Comparison Lab (in `st.session_state`).

### 8.5 Mission mode (`game/missions.py`)
Each mission has: briefing text (with the physics hint), locked/unlocked controls, a target, constraints, and a scoring function based **only on engineering criteria**. After each attempt, show a debrief: what was achieved, which constraints were met, the score breakdown, and a one-paragraph physical explanation of why the result happened.

Missions (choose numbers so each is achievable; **verify achievability in `tests/test_missions.py` by solving each mission with SciPy**):
1. **First Light** — Start the engine and reach stable idle with positive thrust. Teaches why low pressure ratio + low T4 can give no thrust. *(Rev 4 note: in this model a **high** pressure ratio at low T4 leaves no thrust, because the turbine must expand the gas below ambient pressure to return the compressor work. At the 900 K idle there is no thrust above r_p ≈ 19.7, while r_p = 2 still gives thrust. The mission starts at r_p = 30 and teaches that.)*
2. **Takeoff Thrust** — Reach a target static thrust (±2%) without exceeding the blade temperature limit. Score: accuracy to target + temperature margin.
3. **Fuel Miser** — Hit a target thrust with the lowest possible TSFC by choosing pressure ratio and T4. Score: TSFC relative to the optimum found by the solver.
4. **Hot Day at Phoenix** — ΔT_amb = +30 K at sea level: achieve the same thrust as mission 2 without overtemperature. Teaches ambient temperature effects.
5. **Cruise at 11 km** — Altitude 11,000 m, V0 = 250 m/s: maximize overall efficiency while meeting a minimum thrust. Teaches propulsive vs thermal efficiency.
6. **Engine Diagnosis** — One component has a hidden degraded efficiency. The player inspects station temperatures/pressures, identifies the faulty component, and enters their diagnosis. Score: correct identification + attempts used.

**Mission targets (Rev 4).** Each mission scores out of 100 against the best result found with SciPy. "Unlocked" lists the controls the player may change; every other control is locked (τ is always free because it only changes the animation).

| # | Mission | Fixed conditions | Unlocked | Target and constraints | Score | Pass |
|---|---|---|---|---|---|---|
| 1 | First Light | idle (throttle 0 %), starts at r_p = 30 | r_p | positive idle thrust; P5/P0 ≥ 1.2 | 50 for lighting + 50 × idle margin relative to the best r_p | both met |
| 2 | Takeoff Thrust | sea level, static, standard day | r_p, T4,max, throttle | 45 kN ± 2 %; T4 ≤ 1650 K | 40 × accuracy + 60 × T4 margin relative to the least T4 that makes 45 kN | on target, no overtemperature |
| 3 | Fuel Miser | sea level, static, full throttle | r_p, T4,max | 35 kN ± 2 %; T3 ≤ 900 K; T4 ≤ 1650 K | 100 × lowest achievable TSFC / TSFC | constraints met, score ≥ 97 |
| 4 | Hot Day at Phoenix | ΔT_amb = +30 K, sea level, static | r_p, T4,max, throttle | 45 kN ± 2 %; T4 ≤ 1650 K | as mission 2, against the best margin on the hot day | on target, no overtemperature |
| 5 | Cruise at 11 km | 11 000 m, 250 m/s, air flow follows density, T4,max = 1400 K | r_p, throttle | thrust ≥ 4 kN | 100 × η_o / best achievable η_o | enough thrust, score ≥ 97 |
| 6 | Engine Diagnosis | 200 m/s at sea level; one random fault: η_d 0.72–0.78, η_c 0.66–0.72, ΔP_b/P3 0.07–0.10, η_t 0.68–0.74 or η_n 0.76–0.82 | none (Advanced hidden) | name the degraded component | 100, 70, 45, 25, 10 for a correct guess 1–5+ | correct identification |

### 8.6 Comparison Lab
Select two or more saved cases (or preset comparisons: sea level static vs 11 km cruise, cold-air vs two-gas model, η_c 0.85 vs 0.70; Rev 4). Give a one-line physical explanation of the biggest difference for each case. Show side-by-side metrics with differences (absolute and %): station pressures and temperatures, mass flows, works, heat input, thrust, TSFC, all efficiencies. Overlay T-s diagrams for the cases.

### 8.7 Theory & Assumptions page
Renders every governing equation (LaTeX via `st.latex`), grouped by component with station numbers and the implementing file and function (Rev 4). Also shows the full assumption list from 4.1, the static TSFC identity, and the quasi-steady note for spool-up.

### 8.8 Validation page
Runs the Section 6 checks in memory, reusing the check functions in `analysis/validation.py`, and displays pass/fail with residual values and plots (e.g., numerical vs analytical r_p,opt curve). It does not write the report file. Results are cached on the server so the page stays fast on Streamlit Community Cloud. A skipped textbook case is shown as pending (Rev 4).

---

## 9. Investigations (`analysis/investigations.py`)

Generate publication-quality Matplotlib figures (PNG, 300 dpi, labeled axes with units, legends) plus CSV data into `results/`. They are generated offline with `python -m analysis.investigations`, and the outputs are committed, so the deployed app never has to write them. Each investigation must vary at least one parameter with multiple curves for a second parameter.

1. **Pressure ratio effect:** specific thrust and TSFC vs r_p for T4 = 1200, 1400, 1600, 1800 K (the classic carpet). Mark the analytical optimum.
2. **Turbine inlet temperature effect:** thrust, TSFC, and η_th vs T4 for several r_p.
3. **Component efficiency sensitivity:** thrust vs η_c, η_t, η_n each varied 0.7–1.0 (others at default). Identify which component matters most.
4. **Flight condition effects:** thrust and TSFC vs altitude (0–15 km) for several flight speeds; plus η_p, η_th, η_o vs flight speed.
5. **Hot vs cold day:** thrust vs ΔT_amb at fixed T4 limit.
6. **Gas model comparison:** cold-air standard vs two-gas model — percent difference in thrust and TSFC across r_p.
7. **Spool-up response:** time histories for τ = 0.5, 2, 5 s.

Also write `results/investigations_summary.md` with one short paragraph per investigation describing the trend and the physical reason behind it. Use the static-test identity TSFC = V6/(2·η_th·LHV) (Section 6) to explain the static TSFC trends with T4 (investigation 2), altitude (investigation 4) and hot days (investigation 5).

---

## 10. Build phases (follow in order; commit to git after each phase)

1. **Phase 1 — Physics core:** `thermo/` package + `tests/test_components.py`, `test_engine.py`, `test_conservation.py`, `test_analytical.py`. All tests must pass. No UI yet.
2. **Phase 2 — Validation & investigations:** `analysis/validation.py`, `analysis/investigations.py`, generated `results/`. Ask the user to fill in the textbook case if it's still a placeholder.
3. **Phase 3 — Basic UI:** main menu, Free Play with controls, station table, T-s/P-v diagrams, gauges, warnings.
4. **Phase 4 — Animation & visuals:** animated engine cross-section, Sankey diagram, spool-up time simulation, theme polish.
5. **Phase 5 — Game layer:** missions, scoring, debriefs, Comparison Lab, Theory and Validation pages, `tests/test_missions.py`.
6. **Phase 6 — Documentation** *(Rev 5: never run; moved to the end as Phase 11, Section 14.10, so the documents describe the final app)*: complete the README.md (begun in Rev 1 with the Section 13 contents), THEORY.md, final code comment pass, screenshot checklist in README listing which screens to capture for the report. Rebuild `submission/source_code.pdf` with `python tools/export_code_pdf.py`.

Phases 7–11 (Rev 5) are listed in Section 14.10. Section 15 (Rev 7) extends Phase 8. Section 16 (Rev 9) is built after Phase 8 and before the remaining Phase 9 and 10 work.

After each phase, update the progress log in CLAUDE.md and summarize what was built, what was tested, and anything the user should review. Every phase must keep the Section 13 rules satisfied (`tests/test_submission.py` passes).

---

## 11. Code quality rules

- Every function has a docstring stating purpose, inputs with units, outputs with units, and the governing equation it implements.
- Comment every physics line with the equation it represents.
- Use SI units consistently (K, kPa, kJ/kg, m/s, kg/s, N, kW). Convert explicitly; never mix J and kJ silently.
- `thermo/` must not import Streamlit, Plotly, or anything from `ui/` or `game/`.
- No magic numbers in physics code — put them in `constants.py` with comments.
- **Never alter physics equations to make a test pass.** If a test fails, find the actual cause; if an equation in this spec seems wrong, stop and explain the issue to the user instead of silently changing it.
- Handle invalid inputs gracefully (warnings, not crashes).

---

## 12. THEORY.md (for the student's demo preparation)

Write THEORY.md as a study guide for the student who will present this project: walk through each component in order, show its governing equation, explain the physical meaning in plain language, state which assumption it relies on, and give the file and function name where it is implemented. Derive the static-test identity TSFC = V6/(2·η_th·LHV) and use it to explain why static TSFC has a minimum in T4 and then rises, why it falls slightly on hot days at a fixed T4, and why it rises with altitude at fixed T4 and r_p. End with a "likely demo questions" section (e.g., "Why does thrust have a maximum with pressure ratio?", "Why is propulsive efficiency undefined in a static test?", "How do you know energy is conserved?") with concise answers.

---

## 13. Submission and deployment requirements (from the instructor, Rev 1)

The instructor runs the app with `streamlit run app.py`, and it is deployed on Streamlit Community Cloud. Both rely on the following rules.

1. **Entry point.** The app starts with `streamlit run app.py` from the repo root. `app.py` sits at the root, and the rest of the UI code stays in `ui/`. Streamlit puts the entry script's folder on `sys.path`, so `import thermo` (and `ui`, `game`, `analysis`) work with no `sys.path` changes in the code.
2. **Requirements files.** `requirements.txt` has one package per line, listing every non-standard-library package the app imports, each with a pinned minimum version. `pytest` and all other dev-only tools go in `requirements-dev.txt`.
3. **Deployment-safe code.**
   - No absolute paths. Build file paths from `Path(__file__)`.
   - Nothing Windows-only: no backslash path literals, no OS-specific commands or libraries. File names must match their imports exactly, because Linux file names are case-sensitive.
   - No secrets in the repo (`.streamlit/secrets.toml` is git-ignored).
   - The app must not rely on writing files at runtime. Session state lives in `st.session_state` and figures are rendered in memory. Only the offline scripts (`analysis/`, `tools/`) write files, and their `results/` outputs are committed.
   - The README records the Python version used for development, so the same version can be selected on Streamlit Community Cloud.
4. **Source-code PDF.** `tools/export_code_pdf.py` builds `submission/source_code.pdf`. It contains every source file (all `.py` and `.js` files, `requirements.txt`, `requirements-dev.txt` and `README.md`), each under a file-name heading and with line numbers. The student submits this PDF. (Rev 22: third-party code in `vendor/` folders is left out.)
5. **README.** The README must explain how to run the app locally and must state the Python version. It must also hold placeholders for the live app link and the GitHub repository link.
6. **Enforcement.** `tests/test_submission.py` checks rules 1 to 5 automatically.

---

## 14. Experience levels, live graphs and real-world engineering (Rev 5)

Added in Rev 5 (2026-11-29) after the instructor's progress review. Everything in Sections 1–13 still applies unless this section changes it.

### 14.0 Instructor feedback (the reason for this section)

After reviewing the working app, the instructor asked for:

1. **Three experience levels.**
   - **Basic:** for children learning. It must explain how the parts of the engine come together and be understandable with little or no background.
   - **Medium:** for people with some background.
   - **Advanced:** for people with an engineering background, similar to the current app.
2. **Graphs must change dynamically.**
3. **More holistic information:** cost, what you need to build an engine, and failure modes.
4. **In Basic mode, cover the "big ideas"** that are not obvious to children, such as fuel: what it is, why the engine needs it, and where its energy goes.
5. AI assistance is allowed, and she expects the app to be **fairly elaborate**.

---

### 14.1 Non-negotiable rules

1. **One physics model for every level.** Every number in every mode comes from `thermo/run_cycle()` (or the new real-world module in 14.7). Levels change the explanation, the controls, the vocabulary and the units — never the physics. Simplify the explanation, never the truth.
2. **`thermo/` stays pure.** No UI imports, and no level logic.
3. **Real-world data lives in its own module with sources.** Every real-world number (fuel price, CO₂ factor, material temperature limits, costs, comparison objects like "an elephant weighs…") is stored in one data file with its value, units, source, year, and an "approximate / illustrative" flag. **Never invent a number.** Research it, cite it, and if a value is uncertain, give a range and label it. Cost values the user may disagree with (like fuel price) must be adjustable in the UI.
4. **Empirical models are labeled.** Anything not derived from the thermodynamics (blade life vs. temperature, stall-margin heuristics, flameout limits, a simple aircraft takeoff model) goes in a clearly named module, is labeled "approximate engineering rule of thumb" in the UI with its source, and is never mixed into the validated cycle model.
5. **Advanced mode loses nothing.** Every existing feature, page, mission and test keeps working. All existing tests must still pass.
6. **Every phase ends deployable.** After each phase, the app runs with `streamlit run app.py` and on Streamlit Community Cloud, so the project is always submittable even if time runs out.

---

### 14.2 The level framework

- **Level selection is the first screen.** The main menu opens with three large cards:
  - **Explorer** (Basic) — "New to engines? Start here." Ages about 8–12.
  - **Pilot** (Medium) — "Know some science? Fly the engine." High school students and curious adults.
  - **Engineer** (Advanced) — "Thermodynamics background required." The current app.
- The level is stored in `st.session_state` and in the URL query string (so a link opens the right level), and can be switched anytime from a sidebar control. Switching levels keeps the engine's current operating point where it makes sense. *(Rev 28: the switcher is in the top bar, and one current engine is shared by all levels; see 18.4.)*
- **Each level gets its own navigation** — Explorer should not see a "Validation" page in its menu, for example. Advanced keeps the current page set plus the new ones in 14.5–14.7.
- **All teaching text lives in content files**, not hard-coded in UI code: e.g. `content/explorer/*.md`, `content/pilot/*.md`, `content/engineer/*.md`, plus `content/glossary.yaml`. This lets the student edit the wording without touching code.
- **One shared glossary** with three definitions per term (Explorer / Pilot / Engineer). Hovering or tapping a glossary term anywhere shows the definition for the current level.
- **Units and vocabulary per level:**
  | | Explorer | Pilot | Engineer |
  |---|---|---|---|
  | Thrust | "pushing power", shown as everyday comparisons (e.g., how many cars or elephants it could hold up) plus kN in small print | kN, with comparisons available | kN, N·s/kg |
  | Temperature | °C/°F with comparisons (oven, campfire, lava, melting point of the blades) | °C and K | K |
  | Fuel | "fuel tank" level, fuel used per trip in buckets/bathtubs | kg/s, L/h, cost per hour | kg/s, TSFC |
  | Stations | named parts ("squeezer", "fire room") with the real name shown | real names, station numbers optional | station numbers 0–6 |
  
  All comparisons are **computed from the model's real output** using sourced reference values (14.1 rule 3). Example: "holds up 8 elephants" = F / (m_elephant · g). *(Rev 6: the count in this example is illustrative only. The default engine makes 40.8 kN at full throttle, about 0.7 of an adult male African elephant's weight or 2.1 average new cars. The app therefore picks the largest of horse, car and elephant that the thrust matches at least once. It says "pushes as hard as 2.1 cars weigh", which does not contradict "engines push, wings lift" in 14.3.)*

---

### 14.3 Basic mode — "Explorer" (children with little or no background)

#### Audience and style
- Ages about 8–12. Target a grade 4–5 reading level: short sentences, everyday words, one idea at a time. Check every Explorer content file with a Flesch–Kincaid grade calculation in a test (implement the formula directly; don't add a package).
- Large buttons and text, icons, bright but readable colors, very little text per screen, nothing scary. Use the friendly names with the real name next to them, e.g. **"The Squeezer (compressor)"**.
- A **"Read to me"** button on every lesson card that uses the browser's built-in speech synthesis (inside the HTML component; no external service).
- A friendly guide character (an original design — not any existing mascot) who introduces each step in one or two sentences.

#### The big ideas to teach (each one is a short interactive lesson)
1. **Engines push, wings lift.** The engine pushes the plane forward; the wings make it fly. Show a plane with the engine off, then on.
2. **Push air back, go forward.** Newton's third law, shown with a balloon letting go of its air, then with the engine pushing air out the back.
3. **Suck, squeeze, bang, blow.** The four jobs of a jet engine, mapped to intake, compressor, combustor and turbine/nozzle.
4. **Fuel is stored energy.** What jet fuel is (a kerosene-like liquid made from oil; mention sustainable aviation fuel exists), how much energy is packed into it (computed from LHV with a relatable comparison), and that the engine needs air too, because fire needs oxygen.
5. **Energy doesn't disappear — it changes form.** Fuel → heat → fast-moving air. A simplified energy-flow picture (from the real Sankey numbers) shows how much becomes useful push and how much leaves as hot exhaust.
6. **The turbine is a pinwheel that runs the squeezer.** Hot gas spins the turbine; a shaft connects it to the compressor. Show the shaft and both spinning together.
7. **Too hot is dangerous.** The hottest gas is hotter than the metal can handle; engineers use special metals, coatings and cooling air. Show a "blade temperature" meter that turns red past the limit.
8. **Air is thinner up high.** Higher altitude means less air going in, so less push but also less drag on the plane.
9. **Burning fuel costs money and makes CO₂.** A simple "fuel used = money spent and CO₂ made" counter, computed from the model's fuel flow and the sourced CO₂ factor (about 3.16 kg CO₂ per kg of jet fuel; cite it).

#### Explorer activities
*(Rev 8: Section 15 restructures these. Engine Tour is the interactive engine plus the part pages, the big ideas are taught on the part pages and in the missions, and Fuel Lab is the combustor demo and the fuel line page; see the Rev 8 row.)*
- **Build the Engine** (the main way to learn how the parts come together): an empty engine outline; the child adds parts in order (intake → squeezer → fire room → pinwheel → nozzle). Each part placed shows a one-sentence explanation and animates. If they try to start the engine with a part missing or out of order, it explains in kid language what goes wrong (e.g., "No squeezer? The air isn't squeezed, so the fire can't push hard enough"). Only a complete engine runs, using the real model.
- **Engine Tour:** click any part of the animated engine to "zoom in" on it with a short explanation, an analogy (bike pump, campfire, pinwheel, garden-hose nozzle), and what that part does to the air's temperature and pressure (shown with simple up/down arrows and a thermometer).
- **Flight Adventure:** a short trip with take off, climb, cruise and land. One big throttle lever and a fuel tank gauge that drains at the model's real fuel flow rate. The goals are to take off, avoid overheating, and arrive without running out of fuel. Uses a **simple aircraft model** (14.1 rule 4) in its own module, e.g. takeoff requires thrust above a stated fraction of the plane's weight.
- **Fuel Lab:** pour more or less fuel and see what happens: more push, hotter, more fuel used, more CO₂. Ends with the idea that engineers try to get the most push from the least fuel.
- **Quiz and badges:** a 3–5 question multiple-choice quiz after each lesson; badges such as "Engine Builder", "Fuel Expert", "Cool-Headed Pilot". Badges are kept in session state only (no accounts, no personal data).

---

### 14.4 Medium mode — "Pilot" (some science background)

- Real names and real units, with a one-line plain explanation next to every number ("Compressor pressure ratio 12 — the compressor squeezes the air to 12 times its starting pressure").
- **Controls:** throttle, altitude, flight speed, hot/cold day, and the compressor pressure ratio ("how hard the compressor squeezes"). Component efficiencies and gas-model options stay hidden (they're shown as fixed "engine quality" in an info box).
- **Visuals (all live, see 14.6):**
  - The animated engine.
  - **Temperature and pressure through the engine** as a line chart across the parts (intake → nozzle), instead of starting with a T-s diagram.
  - A T-s diagram available under "See the engineer's view", with a short explanation of how to read it.
  - A simplified energy-flow diagram.
  - Thrust, fuel flow, fuel cost per hour and CO₂ per hour gauges.
- **Learn panels:** short "Why?" expanders on each result (why thrust rises with throttle, why the engine makes less thrust when air is thin, what efficiency means), plus a gentle introduction to the Brayton cycle as "the recipe every jet engine follows".
- **Guided missions:** the existing missions adapted for this level, with clearer briefings, a hint button, and debriefs written for a non-engineer. Plus the new **Budget Engine** mission (14.7) in a simplified form.

---

### 14.5 Advanced mode — "Engineer"

- Everything in the current app, unchanged.
- Plus the new real-world engineering features in 14.7 at full depth, and the live-graph upgrades in 14.6.

---

### 14.6 Graphs must change dynamically (all levels)

The current app shows the animated engine live but the plots below it show the end state. Change that:

1. **Every chart updates live** while the engine spools up or runs a time history, in sync with the engine animation and gauges: T-s and P-v diagrams (the cycle visibly grows as T4 rises), temperature/pressure-through-the-engine chart, energy flow, and the performance numbers.
2. **Live strip charts:** thrust, T4, fuel flow and air flow scroll in real time during spool-up and time-history runs, like a test-cell data recorder.
3. **"You are here" performance maps:** precompute curves in Python (e.g., thrust and TSFC vs. pressure ratio for several T4) and show the current operating point as a moving marker that slides along the curves as the user changes settings or the engine spools. This turns the investigations into live charts.
4. **Smooth transitions** when a slider changes: points and lines animate to their new positions instead of jumping.
5. **Implementation (keep it smooth on Streamlit Community Cloud's free tier):** render these charts client-side in the same HTML/JS component as the engine animation, driven by the time-history arrays Python already computes. Do not animate by triggering rapid Streamlit reruns. Use Plotly.js embedded from the installed Python `plotly` package (`plotly.offline.get_plotlyjs()`) or Canvas, so nothing depends on an external CDN. Keep the frame rate reasonable and test that it stays smooth. *(Rev 6: Canvas is used. The embedded Plotly.js would be 4.8 MB, re-sent on every rerun.)*
6. Static report-quality figures (Matplotlib, `results/`) stay as they are for the report.

---

### 14.7 Real-world engineering: cost, what it takes to build, failure modes

Put real-world data in `realworld/data.py` (values + units + source + year + approximate flag) and empirical models in `realworld/models.py`, with tests. Every number shown in the UI from this module has a small "source" link or tooltip. Present at three depths: a picture-and-sentence version for Explorer, a plain-language version for Pilot, and a full version with numbers and sources for Engineer.

#### 14.7.1 Operating cost and environment (computed live from the model)
- Fuel flow → fuel used per hour and per trip, fuel cost per hour (fuel price adjustable, with a sourced default and its date), and CO₂ per hour (sourced emission factor).
- Engineer level also shows cost per unit thrust per hour and how TSFC drives operating cost.

#### 14.7.2 What you need to build a jet engine
An interactive **exploded view** of the engine: click a part to see:
- what it's made of and why (e.g., titanium for the cold compressor stages, nickel superalloys and single-crystal blades in the hot section, thermal barrier coatings, cooling holes);
- how it's made (e.g., precision forging and machining, investment casting of single-crystal blades, additive manufacturing of complex parts);
- the subsystems beyond the thermodynamic model that a real engine needs: bearings and lubrication, fuel pumps and nozzles, ignition, starter, sensors, and the engine control computer (FADEC);
- approximate cost share or relative cost, as a sourced range or clearly labeled illustration.

#### 14.7.3 Design tradeoffs: the Budget Engine
Connect cost to the physics. Let the user choose technology levels, each with a sourced or clearly illustrative cost and its effect on the model:
- **Turbine blade technology:** e.g. basic alloy → nickel superalloy → single-crystal with cooling → with thermal barrier coating. Each sets the maximum allowed T4 and adds cost.
- **Compressor and turbine quality:** sets η_c and η_t, and adds cost.
- **Number of compressor stages / pressure ratio limit.**
The app then shows performance (thrust, TSFC, fuel cost per hour) against build cost, and a new mission asks the user to meet a thrust target and a fuel-cost target within a build budget. Engineer level shows the tradeoff curves; Pilot gets a simplified version; Explorer gets a "pick your parts" version with three choices.

#### 14.7.4 Failure modes
A **Failure Modes** page (depth per level) plus live warnings in the engine view. Each failure mode explains what it is, what causes it, what it looks like in the data, how real engines prevent it, and how the app shows it:
- **Turbine overtemperature and creep:** a **blade life meter** that consumes life faster at higher T4, using a cited rule of thumb or a Larson–Miller-type relation (labeled approximate). Running hot uses up life, which is a cost.
- **Flameout:** the fuel-air ratio too lean to keep burning (cited approximate lean limit); the flame goes out and the engine spools down.
- **Compressor stall / surge:** explained conceptually; flagged with a labeled heuristic (the steady model does not simulate stall itself — say so clearly).
- **Running out of fuel** (fuel starvation).
- **Bird strike / foreign object damage:** an injected event that degrades compressor efficiency, reusing the Engine Diagnosis machinery.
- **Bearing or lubrication failure, icing:** explanation only.
A **Failure Simulator** (Pilot and Engineer) lets the user inject a failure during a run and watch the live graphs and warnings respond, then explains what happened. Explorer gets kid-appropriate versions ("the engine got too hot", "out of fuel").

---

### 14.8 Missions by level

- **Explorer:** Build the Engine, First Flight (take off), Don't Melt It (stay below the blade limit), Fuel for the Trip (arrive with fuel left), Pick Your Parts (simple budget choice). *(Rev 8: Section 15.5 adds Follow the Air; Don't Melt It and Fuel for the Trip are Section 15's should and could tiers.)*
- **Pilot:** the existing missions with guided briefings and hints, plus a simplified Budget Engine and a Failure Simulator challenge ("diagnose what went wrong" with multiple-choice answers).
- **Engineer:** all existing missions unchanged, plus the full Budget Engine and a timed Failure Diagnosis.
Every mission must be proven achievable (and not trivially passed by defaults) in `tests/test_missions.py`, as before.

---

### 14.9 Testing additions

- All existing tests still pass.
- Each level's pages load with no errors (headless browser run), and switching levels mid-session works.
- Every displayed comparison (elephants, ovens, buckets, cost, CO₂) is recomputed in a test from the model output and the sourced constant.
- Every entry in `realworld/data.py` has a source and units (test fails otherwise).
- Explorer content files pass the reading-level check.
- Live graphs: the time-history arrays sent to the component match `run_cycle` at sampled times.

---

### 14.10 Build phases (continue numbering; one fresh Claude Code session per phase is fine)

Previous Phase 6 (documentation) moves to the end as Phase 11, so docs describe the final app.

7. **Framework and live graphs:** level selector, per-level navigation, content-file structure, glossary, unit/vocabulary system; 14.6 live graphs for the existing Advanced mode. Deploy.
8. **Explorer mode:** all 14.3 lessons and activities, the simple aircraft model, quizzes and badges, read-aloud. Deploy. *(Rev 7: Phase 8 also includes Section 15, the interactive engine, part pages and missions by level, which touches Pilot and Engineer too. Section 15's must items come first.)*
9. **Pilot mode:** 14.4 pages, guided missions, learn panels. Deploy.
10. **Real-world engineering:** `realworld/` data and models with sources, cost and CO₂ displays, exploded view, Budget Engine, Failure Modes page and Failure Simulator, at all three depths. Deploy.
*(Rev 9: Section 16 is built after Phase 8 and before the remaining Phase 9 and 10 work. Phase 11 stays last and must finish by 2026-12-03.)*

11. **Documentation and polish:** README, THEORY.md (study guide, including the real-world models and their limits), final comment pass, screenshot checklist for the report and presentation, rebuild the code PDF. Deploy.

After each phase: run all tests, run the app headless and save screenshots to `screenshots/phase<N>/`, commit, push, update the CLAUDE.md progress log, and summarize what to review.

---

### 14.11 Content rules

- Accurate at every level: Explorer simplifies, but never says anything false.
- No invented statistics, costs or temperatures — research and cite, or label as illustrative.
- Analogies must be marked as analogies when they could mislead.
- Keep Explorer friendly and calm; no frightening descriptions of accidents.
- Use original art and characters only; no existing brands, logos or mascots.

---

## 15. Interactive engine, part pages and missions by level (Rev 7)

Added in Rev 7 (2026-11-30). A design extension from the user that mainly affects Phase 8 (Explorer) but also touches Pilot and Engineer. If Phase 8 is already partly or fully built, integrate these changes into it rather than rebuilding. Everything in Sections 1–14 still applies unless this section changes it. Items are tiered **[must]**, **[should]** and **[could]**; the project is due 2026-12-04, so must-tier items come first and every step stays deployable.

### 15.0 Goal

The engine should feel like something you explore and play with, not a picture you look at. Each part of the engine is clickable and leads to its own page, and each level gets missions that fit its audience.

### 15.1 Rules (unchanged)

Every number comes from `run_cycle()` or the sourced `realworld/` module; `thermo/` stays pure; explanations can simplify but never say anything false; the app must stay smooth on Streamlit Community Cloud.

### 15.2 Interactive engine (all levels, depth per level) [must]

- Every part of the engine view is its own interactive region: inlet, compressor, combustor, turbine, nozzle, plus the shaft and the fuel line. Hovering highlights the part and shows its name and live readings for that level. Clicking a part focuses it: the view zooms toward it, the other parts dim, and a panel shows a short summary with a button such as "Explore the compressor →" that opens that part's page.
- Part names are also real, keyboard-focusable links/buttons next to the diagram (Tab + Enter works, screen readers can read them), so the feature doesn't depend on clicking the drawing.
- **Technical note:** clicks inside the drawing must reach Python without a full browser reload, because a reload starts a new Streamlit session and loses state. The current `st.iframe`/`components.html` view is one-way. Use a bidirectional custom component (`components.v1.declare_component` with a local static frontend, no npm build if possible), or another approach that keeps session state, and check it works on Streamlit 1.44 and on Community Cloud. State in the plan which approach was chosen and why.
- **[should]** "Follow the air" mode: one highlighted air parcel travels through the engine with a live readout of its temperature, pressure and speed as it passes each part.
- **[should]** Exploded view: the parts slide apart along the engine axis, and each one stays clickable. This should later connect to the Phase 10 "what it takes to build" content (14.7.2).
- **[should]** Cutaway toggle between the outside casing and the inside view.
- **[could]** Engine sound from the Web Audio API whose pitch and loudness follow the throttle. Muted by default with a clear toggle; no audio files.

### 15.3 Part pages [must]

- One page per part, using a single page with the part in the URL (e.g. `?level=explorer&part=compressor`) so links can be shared. "← Previous part / Next part →" buttons follow the air's path. A small engine map at the top highlights where you are, and clicking another part there jumps to it.
- Text lives in `content/<level>/parts/<part>.md`. Explorer files must pass the existing reading-level test.
- **Explorer version:** friendly name with the real name ("The Squeezer — compressor"), what it does in one or two sentences, an everyday analogy (bike pump, campfire, pinwheel, garden-hose nozzle), a small hands-on demo for that part, "What if this part were missing?", and one quiz question.
  - Demo ideas: compressor — pump a bike-pump button and watch pressure and temperature arrows rise; combustor — a fuel slider that changes the flame and the temperature; turbine — hotter gas spins the pinwheel faster, and the shaft spins the compressor with it; nozzle — narrowing the nozzle speeds up the jet; inlet — thinner air at higher altitude. All values come from the model.
- **Pilot version:** real names and units, temperature and pressure before and after the part as a small live chart, what the part is made of, what can go wrong (link to Failure Modes once Phase 10 exists), and one "Why?" explainer.
- **Engineer version:** the governing equation(s) with station numbers, an efficiency slider for that component alone with its effect on thrust and TSFC, entropy generation, the part's process highlighted on the T-s diagram, and operating limits.

### 15.4 Build the Engine mission (Explorer's first mission) [must]

- A parts tray with shuffled pieces and empty slots along the engine axis. Drag and drop with mouse and touch, plus a tap-to-pick, tap-to-place alternative for phones and keyboard users.
- **Level 1:** place the five main parts in order, with labels. **Level 2:** pictures only, and also connect the shaft and the fuel line. **Level 3:** add one or two parts that don't belong (silly ones that are clearly not engine parts), and earn stars for finishing quickly. (Rev 22: 17.2 replaces how Level 1 and the Level 2 connector spots work.)
- A "Test Run" button. A correct engine starts with a celebration animation and real model numbers. A wrong one shows what goes wrong, with a short kid-friendly explanation for each mistake. Use the actual model wherever it can compute the case: for example, no compressor is r_p = 1, which the model shows gives no thrust. Use correct qualitative explanations where it can't (no turbine: nothing turns the compressor; no shaft: the turbine spins but the compressor doesn't; no fuel: no fire; no nozzle: the gas leaves slowly, so the push is weak; parts out of order: say which part is in the wrong place and why).
- Stars, not failure: encourage retries, and give a hint after two wrong tries.

### 15.5 Missions for each level

Each level has its own mission-select screen with completion status. Every mission is proven achievable in `tests/test_missions.py`, and no mission except tutorials is passed by the default settings.

**Explorer** (stars, encouraging, no harsh failure):
- **[must]** Build the Engine (15.4).
- **[must]** Follow the Air: tap the parts in the order the air travels; each correct tap shows what happens to the air.
- **[must]** First Flight: use one big throttle lever to push the thrust bar past the "needed to take off" line, using the simple aircraft model.
- **[should]** Light It Up: start the engine in the right order (starter spins the compressor → fuel on → spark → the engine runs on its own). Label it a simplified start sequence; the model takes over at idle.
- **[should]** Don't Melt It: reach a thrust goal while keeping the blade-temperature meter out of the red.
- **[should]** Fix the Engine: one part is broken, shown by picture clues (glowing too hot, not spinning). Tap the broken part.
- **[could]** Fuel for the Trip (Flight Adventure), if not already built.

**Pilot** (guided, real numbers, hints available):
- **[must]** The existing Takeoff, Hot Day and Cruise missions with clearer briefings, a hint button, and plain-language debriefs.
- **[must]** Station Detective: drag scrambled temperature and pressure readings to the correct parts of the engine, then check against the live model.
- **[should]** Predict and Test: two engine setups side by side. Predict which gives more thrust or uses less fuel, then run both and see the explanation.
- **[should]** What Went Wrong?: a failure is injected (multiple-choice diagnosis using the station readings).

**Engineer** (all existing missions unchanged), plus:
- **[must]** Predict Then Verify: the app shows the inputs (e.g. r_p, η_c, T2) and asks for a hand-calculated value such as T3, w_c, T5 or V6. The answer is checked against the model within 1 %, and the full worked solution is shown afterward. Randomize the inputs each attempt.
- **[should]** Design Review: meet thrust, TSFC, T3 and T4 limits at the same time (connect to the Budget Engine when Phase 10 exists).
- **[should]** Timed Failure Diagnosis, reusing the Engine Diagnosis machinery.

### 15.6 Look and feel [must]

- Clear hover and focus states, large tap targets (at least 44 px), and smooth animated transitions when focusing a part or switching pages.
- Explorer keeps the friendly guide character, who introduces each part page and mission in one or two sentences.
- Works at phone width (390 px) with no horizontal scroll.

### 15.7 Tests and checks

- All existing tests still pass.
- Part pages load for every part at every level; Previous/Next follow the air's order; URLs with `?part=` open the right page.
- Clicks from the engine component reach Python and session state survives (headless browser test).
- Build the Engine: unit tests for the arrangement checker, covering the correct order and every type of mistake, each returning the right explanation.
- Predict Then Verify: tolerance checks for every question type.
- Keyboard-only run-through of one part page and one mission.

When done with each tier: run all tests, run the app headless, save screenshots to `screenshots/phase8/` (engine hover, focused part, one part page per level, Build the Engine before and after Test Run, each level's mission screen), commit, push, update CLAUDE.md, and say exactly what to click to try it.


---

## 16. Combustor Lab, equation tables, readable part pages and point-to-point diagrams (Rev 9)

Added in Rev 9 (2026-12-01), after the student's second meeting with the instructor. These are the instructor's requests as the student understood them, not exact instructions: the implementation follows their intent, and 16.7 records where the model's physics requires a different route. They come before every remaining should/could item of Sections 14 and 15. Everything in Sections 1–15 still applies unless this section changes it. Items are tiered **[must]**, **[should]** and **[could]**. The project is due 2026-12-04; every step stays deployable, and Phase 11 (documentation, code PDF, final screenshots) finishes by the night of 2026-12-03.

### 16.0 Goal

The combustor is often misunderstood, and the app should teach how it really works. Engineer part pages should explain what every variable in an equation is and what the result means for the hardware. Part pages should be easier to read. Cycle diagrams should be drawn point to point, the way a professor draws them in lecture.

### 16.1 Rules (unchanged)

The validated cycle in `thermo/` stays pure and unchanged. Anything empirical goes in a separate, clearly labeled module with sources. Nothing is invented; every displayed number traces to the model or a cited source. The app stays smooth on Streamlit Community Cloud.

### 16.2 Combustor Lab (Engineer mode, highest priority) [must]

A detailed, continuously animated combustor cross-section that looks like looking into a working jet engine. Suggested placement: a "Combustor Lab" section on the Engineer combustor part page, reachable by clicking the combustor in Engineer Free Play; a better placement may be chosen.

#### 16.2.1 Physical model
A new empirical module (for example `realworld/combustor_zones.py`), labeled approximate, with sources such as Lefebvre & Ballal, *Gas Turbine Combustion*, or Mattingly, *Elements of Propulsion*.
- **Air split** between the zones: swirler/primary, secondary (intermediate), dilution, and optionally liner cooling. Sourced typical values are the defaults; Engineer users can adjust them.
- **Zone equivalence ratios** from the model's overall fuel-air ratio f, the zone air fractions and the stoichiometric ratio already used by `thermo/checks.py`.
- **Zone temperatures.** The primary-zone flame temperature must be realistic for kerosene-air. Constant-cp heat addition overpredicts it badly near stoichiometric, so use a sourced adiabatic-flame-temperature correlation or a similarly defensible method: it peaks near slightly rich and falls off on both the lean and rich sides.
- **Energy consistency.** The mixed-out gas leaving the dilution zone equals T4 from `run_cycle` exactly (tested). Changing the air split changes *where* the heat is, not how much; this is a stated teaching point.
- **Pressure.** P3 at entry, the cycle's combustor pressure loss (ΔP_b/P3) along the length, P4 at exit. Explain that the liner pressure drop is what drives air through the holes, and that the ideal cycle's constant-pressure combustion is an idealization (cite typical real losses).
- **Lean side.** A sourced lean-blowout limit on the primary-zone equivalence ratio. Approaching it, combustion efficiency drops (a cited correlation or a labeled approximation), and the drop feeds into the cycle through the η_b input so thrust reflects it. Below it, flameout.
- **Rich side.** A primary zone above stoichiometric means incomplete combustion there and soot/smoke; tie into the existing overtemperature and stoichiometric warnings.
- If the lab uses fuel flow or f as its input, T4 comes from the same combustor energy balance (its closed-form inverse), so the cycle stays identical.
- **Engineer metrics:** overall and primary-zone equivalence ratio, f, fuel flow, combustion efficiency, pattern factor (T_max − T4)/(T4 − T3), and an approximate residence time if sourced.

#### 16.2.2 The graphic
Client-side in the existing two-way component, not driven by Streamlit reruns.
- Clearly drawn and labeled: compressor air arriving; the combustor **pre-diffuser** (labeled so it is not confused with the engine inlet diffuser, stations 0 → 2) slowing the air; the casing and annulus; the liner; the swirler; the fuel injector; the primary, secondary and dilution holes; the exit to the turbine. Optionally film-cooling slots and the igniter.
- Animated airflow throughout: air entering through the pre-diffuser, splitting into the swirler and the annulus, flowing around the liner, and jetting inward through each row of holes. Particle speed and density follow the model's mass flow and pressure.
- Animated fuel: a spray cone of droplets from the injector that evaporate and mix. Spray density follows fuel flow.
- The swirler's recirculation zone (counter-rotating eddies in the cross-section) anchoring the flame, with a short explanation of flame stabilization.
- An animated, flickering flame confined mainly to the primary zone, colored by temperature with a visible legend. State that the colors are a temperature map, not literal flame color, or offer a "realistic look" toggle.
- The three zones visibly marked (primary, secondary, dilution), with the dilution jets visibly cooling the gas (the color drops toward T4).
- Live labels inside the graphic: inlet T3 and P3, primary-zone peak temperature, secondary temperature, exit temperature (= T4) and P4. Hovering anywhere shows the local gas temperature and pressure.
- A temperature-and-pressure-along-the-combustor chart beneath it, animated in sync.

#### 16.2.3 Nothing static
Every parameter change is visible inside the combustor, with smooth transitions:
- fuel flow or fuel-air ratio: spray density, flame size, brightness and temperature colors, zone temperatures;
- airflow (throttle, altitude, air split): particle speed and density, jet strength through each row of holes, how far the flame reaches, zone temperatures;
- pressure: the labels and the pressure field;
- combustion itself: flame shape, length, color and flicker.

#### 16.2.4 Failure states that look visibly bad
- **Insufficient fuel (lean):** the flame flickers, lifts and breaks up; unburned droplets and pockets pass through; efficiency falls; at the lean limit the flame blows out, with a clear warning and explanation.
- **Too much fuel (rich):** a long smoky flame, soot at the exit, overtemperature warnings.

#### 16.2.5 Controls
Fuel flow or fuel-air ratio, throttle/airflow, the air split between zones, the combustor pressure loss, and quick buttons for "go lean until blowout" and "go rich", with a reset.

#### 16.2.6 Explanations beneath the graphic (not crammed inside it)
- Each zone: what happens there, why it exists, its typical air fraction and temperature, and what goes wrong if it is undersized.
- The swirler and recirculation, the pre-diffuser, the fuel injector, the dilution holes and pattern factor, and why the turbine never sees the peak flame temperature.
- A short "Common misconceptions" box: not all the air goes through the flame; combustion is continuous, not explosions; the flame does not fill the combustor; the combustor's job is stable, complete burning and an even exit temperature, not just "making it hot".

#### 16.2.7 Other levels [should]
Simplified versions of the same graphic on the Pilot and Explorer combustor pages, at their reading levels.

### 16.3 Equations with variables and meaning (Engineer part pages) [must]

For every engine part's equations:
- A **variable table** under each equation: symbol, meaning, units, its live value at the current operating point, and whether it is a user input, a model result or a constant.
- A short **"What this means for the engine"** explanation that connects the result to the hardware, written for an engineer who is not a propulsion specialist. For example: a higher r_p raises T3, which means more compressor work the turbine must supply, which lowers T5 and leaves less energy for the nozzle.

### 16.4 More readable part pages (all levels) [must]

Slightly larger explanation text and more comfortable line spacing. Short sections with clear headings and a "Key idea" callout. The same order on every part page: what it does → equations → variables → what the numbers mean → limits (levels that show no equations skip those two). Modest, not a redesign.

### 16.5 Diagrams drawn point to point (T-s, P-v and similar) [must]

When a parameter changes, the old cycle is not stretched to the new values. It is redrawn the way a professor draws it in lecture:
- The previous cycle fades to a faint ghost. The new cycle is traced like a pen, process by process along the real process paths (from state 0/2 to 3, 4, 5 and 6), with each state marker and label appearing as the pen reaches it.
- A "Replay drawing" button and a drawing-speed control. Reduced-motion settings are respected.
- How this works with the spool-up playback is decided and explained (for example, trace the target cycle once and show the live operating point as a moving dot instead of redrawing every frame).
- Rev 21 (final round): every time the steady target cycle changes, the axes are set first to fit the previous and new cycles and stay fixed for the whole drawing; the pen moves at a steady on-screen pace, process by process (0 to 2 only when V0 > 0), with T-s and P-v in step; rapid changes are drawn once, 250 ms after the last one, and a change mid-drawing restarts it cleanly; a rerun with an unchanged cycle (hash of the path data) never restarts, resets or snaps the drawing; during a spool-up the target is drawn once and live states are moving dots only; an "Animate drawing" toggle overrides prefers-reduced-motion.

### 16.6 Tests and delivery

- All existing tests still pass.
- Combustor model: the zone air fractions sum to 1; the mixed-out exit equals `run_cycle` T4 exactly; the flame temperature peaks near stoichiometric and stays within the sourced realistic range; the lean-blowout and rich warnings trigger at the right equivalence ratios; the efficiency drop near the lean limit flows into thrust; every new constant has a source.
- Equation tables: every live value matches the model.
- Headless browser run: the combustor animates (frames change over time), responds visibly to each control, and shows the lean and rich failure states; the trace animation runs on a parameter change; no exceptions or JS errors; 390 px works.
- Screenshots in `screenshots/phase-combustor/`: normal operation, lean near-blowout, blowout, rich, a changed air split, an equation table, and the T-s diagram mid-trace.
- Workflow: one git branch per step, merged to main only after the tests and headless checks pass, so the live app keeps working. After each push the user reboots the Streamlit Community Cloud app, which has served stale modules after big pushes. Commit, push, update CLAUDE.md, and say what to click.

### 16.7 Notes on the physics (Rev 9)

Facts about the model that decide how some requests are met:
1. **The efficiency drop must act through the fuel flow.** At a fixed T4 (Free Play's input), a lower η_b only burns more fuel to reach the same T4, and thrust rises slightly (the Phase 1 note on η_b). For a combustion-efficiency drop to lower thrust, the lab's input is the fuel flow: T4 = (f·η_b·LHV + cp_c·T3)/((1 + f)·cp_h), the closed-form inverse of Section 4.5's balance with fuel mass (without fuel mass, 1 + f becomes 1), and `run_cycle` is called with that T4 and η_b, so its f equals the lab's f.
2. **The default cycle has no combustor pressure loss** (ΔP_b/P3 = 0, Section 4.1 item 8), so nothing would push air through the liner holes. The lab starts at a sourced typical loss and shows that at zero loss the jets stop: the ideal constant-pressure combustor is an idealization. Free Play keeps its own setting.
3. **The cold-air standard's constant cp understates the hot gas's heat capacity,** so at a given T4 the cycle's f is lower than a real combustor would need (default engine, full throttle: f = 0.0186, overall φ = 0.27; idle: f = 0.0063, φ = 0.093). A realistic flame-temperature method applied to the cycle's f cannot also land exactly on T4 at the exit. The zone model keeps the exact-T4 rule of 16.2.1, reconciles the two downstream of the flame, and shows the size of the difference as a lesson about the constant-cp idealization.
4. **A rich primary zone at high power is normal** for conventional rich-burn and RQL combustors, which run the primary zone rich for stability. It is shown as a caution and a teaching point, not a failure. Smoke and unburned fuel at the exit need the gas to stay rich beyond the intermediate zone; overtemperature is T4 above the blade limit (Section 7).
5. **A one-dimensional zone model has a perfectly mixed exit,** so the pattern factor's T_max needs a sourced correlation or typical value and is never computed from invented geometry. The same holds for residence time.

### 16.8 Build order

Section 16 is built after Phase 8, before every remaining should/could item of Sections 14 and 15 and before the remaining Phase 9 and 10 work. Phase 11 (documentation) is last and finishes by the night of 2026-12-03. Cuts are recorded in the revision history when they are decided.

---

## 17. Build the Engine fixes and the Test Flight sandbox (Rev 22)

The instructor's review of the submitted app, as relayed by the student on 2026-12-19. Where this section differs from the request, 17.9 says what changed and why.

### 17.0 Goal

1. **Build the Engine (Explorer):** Level 1 cannot be got wrong, and the Level 2 fuel line and shaft each have one obvious spot.
2. **Test Flight (new page, all levels):** pick an engine you built, put it on an aircraft and fly it. The handling is arcade-style; the engine performance is real.

### 17.1 Rules

- The rest of the app is approved. No existing feature, page, physics or mission changes except where this section says so. `thermo/` is unchanged.
- The tag `final-submission` (565f825) never moves.
- Aircraft aerodynamics are empirical: they live in labeled modules under `realworld/`, apart from the cycle (14.1 rules 3 and 4). Every number is sourced, or is a range or illustrative value labeled as such. Prefer textbooks (Raymer; Anderson), NASA and manufacturers over Wikipedia.
- One branch per step, merged to main only after the full suite (exit code 0, current and minimum versions) and the headless browser checks on current Streamlit and 1.44.
- No new Python dependency, no CDN and no npm build step.

### 17.2 Build the Engine fixes [must]

**Level 1, a shape sorter:**
- Each part has its own silhouette: inlet = funnel, compressor = stepped cone, combustor = rounded can with a flame mark, turbine = fan wheel, nozzle = narrowing cone. Its slot shows the matching outline.
- Shape is never the only cue: part and slot also share a color and the part's name.
- A part fits only its own slot. On any other slot it glides back to where it came from, with a friendly nudge ("That shape doesn't fit here, try another spot"). A bounce is never a mistake, never counts as a try and never costs a star.
- Tap and keyboard: with a part picked up, only the matching slot is highlighted and accepts it.
- The engine runs by itself when the fifth part is placed. Level 1 always earns three stars.

**Level 2, dedicated connector spots:**
- The fuel line has one spot, directly above the combustor slot. The shaft has one spot, on the engine centerline, spanning compressor to turbine.
- Each connector spot accepts only its own connector, and connectors do not go in the row; a wrong drop bounces back as in Level 1.
- The five main parts can still go in any row slot and are judged at Test Run, so Level 2 still teaches the order.

**Level 3** keeps its current challenge: five possible fuel spots, a middle spot that takes anything, silly pieces, stars for speed.

The fit rules are one pure function in `game/build_engine.py`. Python sends the allowed slots with the payload and checks them again when the arrangement comes back. `check()` still judges every level.

### 17.3 Which engine flies [must]

- **Choices by level:**
  - Explorer: the engine from Build the Engine once it has been completed, or the standard engine until then.
  - Pilot: the standard engine or a Budget Engine design.
  - Engineer: those two, plus the current Free Play setup and any saved Comparison Lab case.
- *(Rev 28: the choice made here becomes the app's current engine; see 18.4.)*
- **What is taken from a setup:** the design values (air flow, r_p, maximum T4, efficiencies, losses, gas model, blade limit) and the spool time constant. The flight replaces its altitude, speed, hot-day offset, throttle and density option; the page says so.
- **Shown before takeoff:** static thrust, design air flow, r_p, maximum T4 and its blade limit, and the component efficiencies.

### 17.4 Engine performance in flight [must]

- **Air flow:** m_dot = m_dot_design * spool * rho_02/rho_SL, with rho_02 = P_02/(R*T_02) from `run_cycle`'s own station 2. At V0 = 0 this equals the ambient-density scaling of Fly the Engine (Rev 20); ram compression adds to it at speed. The result is passed to `run_cycle` as `m_dot_a` with `scale_mass_flow_with_density` off, so density is never counted twice.
- **Table axes:** power level (0-100 %), altitude (0-15 km) and flight speed (0 to Mach 0.85). Power level p = (T4 - T4_idle)/(T4_max - T4_idle) is the throttle in steady running and the spool state during a transient, so the Section 5 lag moves along the same axis.
- **Table contents:** smooth quantities, not thrust itself: the fuel-air ratio, V6^2 (continued below zero where P5 < P0), T3, P3 and whatever else the T-s diagram needs. The browser rebuilds thrust = m_dot*((1 + f)*V6 - V0), fuel flow = f*m_dot and TSFC. Above 11 km T0 is constant, so every per-kilogram quantity is constant too.
- **Accuracy:** at random points, for every engine the page can offer, thrust and fuel flow are within 0.5 % of `run_cycle` wherever thrust is at least 10 % of that engine's static thrust; below that, thrust is within 0.5 % of the static thrust. The grid is refined until this holds.
- **Transients:** the exact solution of the Section 5 lag (`step_T4`), with the engine's own time constant.
- **Fuel:** burns from the tank at the table's fuel flow. An empty tank is a flameout: no fuel, no thrust, and the spool runs down with the same time constant. The cycle cannot compute an unlit engine, so this is labeled a simplification and windmilling drag is left out.
- **Warnings** use `run_cycle`'s own thresholds on the interpolated state, with the engine's own blade limit.
- **Limits, stated on the page:** subsonic, no inlet shocks, fixed pressure ratio and efficiencies at every condition, and no compressor map, so no engine stall or surge.

### 17.5 Aircraft and flight model [must]

- **`realworld/aircraft.py`:** one original illustrative jet, sized for this engine class and labeled illustrative. Mass, wing area, aspect ratio, C_D0, Oswald efficiency, C_L,max, lift slope and rolling friction are each a sourced typical value or a value chosen from a sourced range. The user chooses the fuel load and one or two engines.
- **Point-mass equations:**
  - Lift: C_L = C_L_alpha*(alpha - alpha_0) up to C_L,max; past the stall angle lift falls and the stall warning shows.
  - Drag: C_D = C_D0 + k*C_L^2, k = 1/(pi*e*AR).
  - Along the path: m*dV/dt = T*cos(alpha) - D - W*sin(gamma). Across it: lift, bank angle and weight turn the velocity vector.
  - Mass falls as fuel burns. The atmosphere is `thermo/atmosphere.py`.
- **Ground:** rolling friction, brakes, lift-off, touchdown, and hard-landing and crash detection by sink rate, bank and terrain.
- **Weak engines must be able to fail.** The runway length is fixed and labeled illustrative, so a weak engine with a heavy fuel load on one engine runs out of runway. The tests prove one failing and one succeeding setup.
- **Speed limit:** the engine table and the drag polar end at Mach 0.85, so a limiter reduces power as the aircraft approaches it. The HUD then says clearly that this is the model's validity limit, so it does not look like a fault. [should] A sourced transonic drag rise.
- **Two implementations, one set of equations:** `realworld/aircraft.py` is the reference and `ui/frontend/flight_physics.js` is its twin, at a fixed time step with interpolated rendering. The physics file has no drawing code, so the tests can run it alone.

### 17.6 The 3D world [must]

- **Three.js:** one pinned release in `ui/frontend/vendor/three/` with its license file, loaded only by this page. Vendored code is listed in the README and left out of `source_code.pdf` and the source-text checks.
- **In the browser:** the whole game loop. Python sends the table and settings once, and hears back only when a mission ends, so a Streamlit rerun never resets a flight in progress.
- **World:** sky and sun, gently rolling procedural terrain around a flat runway, distance fog, and a few landmarks that give a sense of speed.
- **Aircraft:** an original low-poly jet made of simple shapes, with no real aircraft or brand. *(Rev 28: replaced by the aircraft of 18.6.)* One or two engines are shown as chosen, and the exhaust glow scales with thrust.
- **Cameras:** chase and cockpit.
- **Keyboard:** pitch, roll, throttle, brakes, camera, pause and reset, with the keys listed on the page. The page must not scroll while flying. [should] Touch controls.
- **Time speed-up** 1x to 8x, by running more fixed steps per frame: at real speed the default engine needs roughly 10 minutes to reach 11 km.
- **Speed target:** 60 fps on a typical laptop. Headless checks cannot measure this; the student confirms it on their own machine.
- **No WebGL:** a clear message instead of a blank frame.

### 17.7 HUD and levels [must]

- **All levels:** speed, altitude, climb rate, heading, throttle, thrust, T4 (red above the blade limit), fuel flow and fuel remaining. Warnings: stall, overtemperature, low fuel, flameout.
- **Explorer:** simple words, large indicators, and auto-leveling that gently returns the aircraft to level flight when the keys are released. The Explorer reading-level test covers the new text.
- **Pilot:** real units.
- **Engineer:** adds TSFC, T3 and a small live T-s diagram of the current operating point.

### 17.8 Missions [must unless marked]

| Mission | Levels | Scored on |
|---|---|---|
| Free flight | all | not scored |
| Climb to 3,000 m | all | reaching the height; time and fuel used |
| The thin air (climb to 11 km) | Pilot, Engineer | reaching the height; the engine staying within its limits |
| Cruise to a waypoint | Pilot, Engineer | fuel used, against the best the reference model finds |
| Land on the runway [should] | all | sink rate, speed and position at touchdown |

- **Debrief:** explains why the engine behaved as it did, with the flight's own numbers, for example "41 kN at sea level but 14 kN at 11 km, because the air is thinner".
- **Trust:** the browser sends a once-per-second flight log. Python recomputes the debrief's engine numbers with `run_cycle` and does the scoring.
- **Achievable:** the tests fly each mission in the Python reference with a scripted pilot and pass it, and show that doing nothing does not pass.

### 17.9 Notes and departures from the request

1. **A thrust table cannot meet 0.5 %.** Probed on 2026-12-19: interpolating thrust directly is about 5 % off between altitudes, and up to 70 % off where a weak or high-r_p engine stops making thrust. Interpolating V6^2 and the fuel-air ratio brings the default engine to 0.06 % on a 21 x 12 x 16 grid. Relative error has no meaning where thrust passes through zero, so 17.4 switches to a share of static thrust there.
2. **Every correct Build the Engine result is the same engine,** because the mission is about order, not design. Explorer therefore flies the standard engine under the child's own achievement. [should] Pick Your Parts designs can also be flown, which gives Explorer engines that really differ.
3. **Level 1 runs by itself** when complete. With no wrong answer possible, a Test Run button would have nothing to test.
4. **Level 2's fuel spot shows where the combustor goes,** because it sits above that slot. This is accepted: the request puts clarity first.
5. **The pressure ratio is fixed in flight.** A real engine's changes with speed and altitude along its compressor map.
6. **Climbs are scored on height and fuel, not time.** 60 points for the height and 40 for fuel against the best constant-speed climb; the time is shown but not scored. A fast climb at full throttle already uses little fuel.
7. **"Best" means the best the scripted pilot finds** over a set of speeds (and heights, for the cruise) with the same engine and load, not a proven optimum. A player can beat it slightly.
8. **The cruise mission starts in the air** at 8,000 m and 200 m/s, with the waypoint 120 km away and 40 degrees to the right, and must end at 7,800 m or higher, so trading height for distance is not counted as saving fuel. It passes at up to 25 % more fuel than the best flight.
9. **The landing uses one engine.** The cycle still makes thrust at the 700 K idle, and the aircraft has no flaps or airbrakes, so two idling engines push harder than the drag on the approach. Explorer needs only a soft touchdown on the runway; Pilot and Engineer must also stop on it.
10. **The touchdown comes from the physics' own record,** not from the nearest one-second sample, which can be a second early and miss the flare.
11. **The fast-cruise debrief splits the extra fuel** into drag at that speed and an estimate of the fuel behind its extra kinetic energy, because drag alone explains only part of it.

### 17.10 Tests

- **Build the Engine:** the fit rule for every part and slot at each level; the nudge never adds a try; Level 1 completes and runs by itself; the Level 2 connector spots; Level 3 unchanged. Browser: drag, touch, tap and keyboard.
- **Tables:** the 17.4 accuracy at random points; V0 = 0 equals the Fly the Engine scaling.
- **Flight physics, Python against closed forms:** level flight (lift = weight, thrust = drag at the trim speed), stall speed, and steady climb rate = excess power/weight.
- **JavaScript against Python:** the same cases within 2 %, run in a headless browser on the physics file alone.
- **Missions:** achievable and not passed by default, as in 17.8.
- **Browser, on current Streamlit and 1.44:** frames advance, each control changes the aircraft state, the HUD matches the physics, each warning can be made to appear, a rerun does not reset a flight, the other pages still work at 390 px, and there are no exceptions or JS errors.

### 17.11 Build order

| Step | Content |
|---|---|
| F0 | Build the Engine fixes (17.2), merged on their own first |
| F1 | Engine tables, aircraft and flight model, Python reference, JS twin, tests (17.4, 17.5) |
| F2 | 3D world, aircraft, cameras, controls (17.6) |
| F3 | Engine selection, engine coupling, HUD, per-level variants (17.3, 17.7) |
| F4 | Missions, debriefs, polish (17.8) |
| Feel | Two or three rounds of the student's feedback on how the flying feels |

After each step: update SPEC, CLAUDE.md and THEORY.md (the new models with sources and limits), save screenshots to `screenshots/flight/`, commit, push, say what to click, and remind the student to reboot the Streamlit Community Cloud app.

---

## 18. K.B. Aerospace redesign (Rev 28)

The instructor asked for the app to be "leveled up". The features are approved; the interface still looks like a generated Streamlit app. This section gives the whole app one company identity, an app shell, a 3D home screen and a better aircraft. Where it differs from the request, 18.9 says what changed and why.

### 18.0 Goal

1. Every page looks like it comes from one company, **K.B. Aerospace Corporation**: confident, fast, forward-leaning.
2. The app reads as an application, not as a list of Streamlit elements.
3. The home screen is the company's hangar, with the aircraft and the student's current engine.

### 18.1 Rules

- Physics, features, missions, scoring and content are unchanged. Only the look, the arrangement and the points listed in 18.4 change.
- No USC logos or marks; colors only. Nothing is loaded from a CDN, and there is no npm build step.
- All text meets 4.5:1 contrast on its background. Status is never shown by color alone.
- The scientific scales (temperature colors, data-series colors, status colors) do not change. Brand colors are for the interface only.
- The tag `final-submission` (565f825) never moves.
- One branch, `kb-redesign`, for both steps. It is merged once, after the full suite (exit code 0, current and minimum versions) and the headless checks on Streamlit 1.67 and 1.44, because Streamlit Community Cloud deploys `main`.

### 18.2 Brand [must]

- **Logo:** `assets/brand/kb_logo.png` is the original and is never edited. `tools/make_brand_assets.py` derives from it: the full logo with a transparent background, a version for dark backgrounds (light lettering, cardinal KB with a light outline, gold contrail and jet), the KB mark, and the favicon. Traced (vector) versions are compared with the original at full size; where edges or letter shapes are not clean, the original pixels with a transparent background are used instead.
- **Use:** KB mark in the favicon and the top bar; full logo on the home screen and in a short splash, once per session.
- **Footer on every page:** "K.B. Aerospace is a student project by Keenan Smith and Brandon Avelar."
- **Colors:** near-black and charcoal surfaces, near-white text, USC Cardinal #990000 for buttons, active states and accent surfaces (with white text), Gold #FFCC00 for highlights, links, key numbers and the contrail accent lines.
- **Type:** Russo One for headings and a clean sans for text and readouts. Both are OFL-licensed and stored in the repo with their licenses.
- **Tokens:** `ui/tokens.py` is the only place for interface colors, fonts, spacing, radii and motion. The CSS, the browser components, the HUD, the charts and the 3D scenes read from it, and `.streamlit/config.toml` must match it.

### 18.3 App shell [must]

- A persistent top bar: KB mark, navigation, the current engine and the level selector. Streamlit's sidebar, header and menu are hidden. On phones the bar folds into one menu button.
- Pages have a main visual area and a side panel, tabs for secondary content, and few expanders. Page content stays the same.
- Hover states, short transitions, and the gold contrail as the recurring accent (dividers, progress, active tabs). Reduced-motion settings switch the motion off.

### 18.4 One current engine [must] (replaces part of 14.2 and 17.3)

- The session has one current engine: the design values and spool time constant on the Free Play bench, with a name and the level that last changed it (`ui/current_engine.py`). It stands in the hangar, is named in the top bar, runs on the engine pages and flies in Test Flight.
- **Hidden controls (changes 14.2):** a control that a level hides no longer returns to its standard value if it belongs to the engine (r_p, T4, air flow, efficiencies, losses, gas model, fuel, blade limit, tau). Hidden flight conditions (altitude, speed, hot day) still run at their standard values.
- Free Play changes apply at once. Budget Engine designs, saved cases and Explorer engines have an "Install this engine" action, so browsing never overwrites the engine.
- "Use the standard engine" is available in the Engine Lab and in the top bar.
- **Explorer:** when the current engine is very different from the standard one, or cannot make thrust, and was changed at another level, the page shows a friendly note ("This engine was changed in Engineer mode") and a large "Use the standard engine" button. "Very different" means: static full-throttle thrust below half or above one and a half times the standard engine's, or T4 above the blade limit.
- Missions keep their own fixed engines. Flight missions fly the current engine.

### 18.5 Hangar home screen [must]

- The K.B. aircraft stands in a branded, well-lit hangar: the logo on the back wall, cardinal and gold floor markings. The current engine is on a display stand outside the doors.
- The cockpit opens Test Flight. The engine opens the **Engine Lab**, a hub for the test cell, the engine's parts, the Combustor Lab, and Build the Engine or the Budget Engine, by level. Hovering shows a short label.
- The menu is to the right of the scene: missions, the level's other pages, and the level selector. On phones the scene is above the menu. On a first visit the menu shows the three level cards of 14.2.
- Every clickable object in the scene also has a real button.
- It uses the vendored Three.js and draws only when something changes. A still image shows at once and stays if WebGL is not available.

### 18.6 Aircraft [must]

- One procedural aircraft (`ui/frontend/aircraft.js`) in the hangar and in Test Flight. Its silhouette echoes the jet in the logo: pointed nose, swept wings, single fin, clean canopy. It copies no real aircraft. Span and wing area are those of `realworld/aircraft.py`.
- Smooth lofted fuselage, airfoil-section wings and tail, glass canopy, detailed nozzle, panel lines, physically based materials with environment lighting and soft shadows.
- Livery: cardinal fuselage, a gold stripe that sweeps along the body like the contrail, the KB mark on the fin, dark and silver accents.
- It follows the flight: ailerons, elevators and rudder move with the controls, the landing gear folds after takeoff and comes out for landing, the exhaust glow scales with thrust, and two nozzles show when two engines are chosen.
- The frame rate stays smooth: the automatic quality control drops shadows and reflections before resolution. `flight_physics.js` and `realworld/flight_model.py` are unchanged.

### 18.7 Tests

- Contrast of every text and surface pair; `config.toml` equals the tokens; interface colors only in `ui/tokens.py`; the scientific scales equal their previous values; the original logo's hash; fonts with licenses; no CDN links.
- The current engine reaches the hangar, the top bar, the part pages and the Test Flight payload at every level; reset works; mission engines are unaffected; the Explorer note appears exactly when 18.4 says.
- Top bar and footer on every page of every level.
- Browser, on Streamlit 1.67 and 1.44: cockpit and engine by click, button and keyboard; the still image without WebGL; reduced motion; no horizontal scroll at 390 px; control surfaces, gear and glow follow the flight; no exceptions or JS errors.

### 18.8 Build order

| Step | Content |
|---|---|
| 1 | Prototype: brand and tokens, app shell, current engine, aircraft, hangar home, Engine Lab, Engineer Free Play. Screenshots in `screenshots/redesign/`, then **stop** for the student's approval |
| 2 | Every page at every level in the new style; the aircraft in Test Flight; tests, documents, code PDF, merge |

### 18.9 Notes and departures from the request

1. **Cardinal is never text on a dark surface.** #990000 on near-black is about 2:1. White on cardinal (about 9:1) and gold on near-black (about 13:1) are used instead.
2. **The gear and the rudder are visual only.** The flight model has no gear drag and no yaw control, and it stays unchanged. The rudder follows the roll input.
3. **Streamlit Community Cloud may add its own badge** to the page. The app cannot remove it.
4. **Results come first.** After a mission is scored, its debrief is above the engine, and the submit button is in the side panel with the controls.
5. **Secondary content is in tabs:** Validation (textbook case first), Theory (by component), the Combustor Lab topics, the Engineer part pages, and the cost, "Why?" and Brayton panels of Fly the Engine. Their words are unchanged.
6. **The few expanders that stay** hold optional detail: the engineer's tables in Pilot debriefs, the worked solution of Predict Then Verify, Pilot's engine quality numbers, and Test Flight's engine chooser and list of what is real. Mission hints open from a button.
7. **The Glossary has a switch** that shows all three levels' definitions, in place of one expander per term.
8. **Landing gear:** it folds above 60 m over the runway and comes out below it, in 2.2 s. The glow follows the thrust as a share of the engine's maximum.
9. **Frame rate:** below 45 fps Test Flight drops shadows, then reflections, then resolution. The 3D world keeps its own natural colors (sky, sand, runway); the interface on it uses the tokens.
