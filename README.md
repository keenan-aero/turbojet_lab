# Jet Engine Test Cell

An interactive turbojet test-cell simulator for AME 310 Engineering Thermodynamics
(USC, Fall 2026). The engine is modeled as a chain of steady-state steady-flow
devices (diffuser, compressor, combustor, turbine and nozzle). The physics lives in
the `thermo/` package, which is kept separate from the Streamlit interface.

One engine model is explained at three levels: **Explorer** (ages 8 to 12),
**Pilot** (some science background) and **Engineer** (thermodynamics background).

- **Live app:** https://turbojet-test-cell.streamlit.app/
- **GitHub repository:** https://github.com/keenan-aero/turbojet_lab

## Python version

Developed and tested with **Python 3.12.10**. When deploying on Streamlit Community
Cloud, choose **Python 3.12** under *Advanced settings*.

Package versions used in development: numpy 2.5.5, scipy 1.18.1, pandas 3.1.1,
matplotlib 3.11.2, plotly 7.2.0, streamlit 1.67.0, pyyaml 6.0.4. `requirements.txt`
gives the minimum versions (numpy 2.0, scipy 1.13.1, pandas 2.2.2, matplotlib 3.9,
plotly 5.18, streamlit 1.44, pyyaml 6.0.1). The test suite was also run against exactly
those minimums. PyYAML reads the shared glossary, `content/glossary.yaml`. Streamlit 1.37 to
1.43 show a spurious "Page not found" dialog when a page is opened by its URL, so
1.44 is the minimum.

Streamlit compatibility: newer Streamlit replaced `use_container_width=True` with
`width="stretch"` and added button icons; the app checks which the installed version
supports (`ui/theme.py`). The animated engine, the Combustor Lab and the drag-and-drop
boards, and Test Flight, are one two-way custom component (`ui/tc_component.py`, a static page in
`ui/frontend/` declared with `components.v1.declare_component`; no npm build), which
works the same from Streamlit 1.44 up.

The fonts in `ui/frontend/fonts/` (Russo One and Barlow) are under the SIL Open Font
License, with their license files beside them. Nothing is loaded from a CDN.

Third-party code in the repository: `ui/frontend/vendor/three/` is Three.js r170 (MIT,
license beside it), unmodified, used only by Test Flight and left out of the code PDF.
Test Flight needs a browser with WebGL; without it the page shows a message instead.

## Run the app locally

Run these commands from the repo root.

Windows (PowerShell):

```
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

macOS or Linux:

```
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens in your browser at http://localhost:8501. If PowerShell blocks
`Activate.ps1`, you can skip activating and run
`.venv\Scripts\python -m streamlit run app.py` instead.

## Using the app

- **Hangar (home screen):** the K.B. Aerospace hangar in 3D, with the aircraft and the
  engine you are working on. Click the cockpit to fly (*Test Flight*) or the engine to
  open the *Engine Lab*, the hub for the test cell and the engine's parts; both also have
  buttons. On the first visit the menu beside it shows a card for each level. Browsers
  without WebGL see a still picture.
- **Top bar (every page):** Hangar, Engine Lab, Test Flight, Missions, *More* for the
  level's other pages, the current engine, and the level selector. On phones it is one
  *Menu* button. The level is also in the URL (`?level=explorer`, `pilot` or `engineer`),
  so a link opens the right level.
- **One current engine:** the engine set up in Free Play, or installed from the Budget
  Engine, a saved case or an Explorer mission, is used in the hangar, on the engine pages
  and in Test Flight at every level. Flight conditions that a level hides stay standard.
  *Use the standard engine* (top bar or Engine Lab) goes back. Missions have their own
  fixed engines, except that flight missions fly the current one.
- **The clickable engine (every level):** hover a part of the cutaway (intake,
  compressor, combustor, turbine, nozzle, shaft or fuel line) for its live readings;
  click it to zoom in, dim the rest and open a summary with an *Explore* button. The
  same parts are buttons beside the drawing, for the keyboard and screen readers.
- **Test Flight (every level):** choose an engine (standard, the one you built, a Budget
  Engine design, your Free Play setup or a saved case, depending on the level), one or two
  engines and a fuel load, and fly it on an illustrative K.B. Aerospace jet in 3D; its
  ailerons, elevators, rudder, landing gear and exhaust follow the flight (gear and rudder
  are visual only). A takeoff check says
  beforehand whether it can take off, and why not. W and S move
  the throttle, the arrow keys steer, Space brakes, C changes the view, T speeds up time,
  P pauses and R starts again; phones and tablets get touch controls. The
  engine numbers are `run_cycle`'s, and the page lists what is real and what is
  simplified. Missions: climb to 3,000 m and land (every level); climb to 11 km and cruise
  to a waypoint on the least fuel (Pilot and Engineer). Each ends with a debrief that
  explains, with the flight's own numbers, why the engine did what it did; the Missions
  pages show which are completed.
- **Engine Parts:** one page per part (`?part=compressor` links straight to it), with
  a live map of the engine (click another part to jump) and Previous/Next along the
  air's path. Explorer gets the guide Breezy, *Read to me*, an analogy, a hands-on
  demo computed with the model, "What if it were missing?" and a quiz question. Pilot
  gets a live before/after chart, materials, what can go wrong and a "Why?". Engineer
  gets the governing equations, each with a table of its variables (meaning, units, live
  value, input or result) and a plain "what this means for the engine", an efficiency
  what-if, entropy generation, the highlighted T-s process and the operating limits.
  Every level shows a "Key idea" and the same section order.
- **Combustor Lab** (Engineer combustor page, `?level=engineer&part=combustor`): set the
  fuel flow, air flow, altitude, air split between the zones and pressure loss, and see
  each zone's equivalence ratio and temperature (chemical-equilibrium flame temperatures
  from NASA data), where the heat is released, the hole-jet speed and the engine's
  thrust, in an animated cross-section (air, fuel spray, recirculation, flame, hole jets)
  with a temperature and pressure chart. *Go lean until blowout* and *Go rich* animate
  the failure states. The exit is always the cycle's T4; THEORY.md explains the model and
  its sources. In Engineer Free Play, click the combustor and *Open the Combustor Lab*.
- **Pilot learning:** Fly the Engine has "Why?" explainers under its results and a
  four-step Brayton-cycle introduction with the engine's live numbers.
- **Cost and CO2:** Explorer gets a fuel, money and CO2 counter, Pilot per-trip numbers, and
  Engineer an operating-cost section (cost per kN of thrust per hour). Explorer's *Fuel for
  the Trip* flies take-off, cruise and landing on the model's fuel flow; badges show on the
  Explorer mission screen.
- **Exploded view and Budget Engine:** the engine pages have an *Exploded view* toggle
  (the parts slide apart and stay clickable, with the systems a real engine also needs);
  every part page says how the part is built; the *Budget Engine* page (Pilot, Engineer)
  trades technology against an illustrative build cost and the model's fuel cost, with
  missions at every level (Explorer *Pick Your Parts*).
- **Failure Modes** (every level) and the **Failure Simulator** (Pilot, Engineer): what
  can go wrong and how engines prevent it; inject a bird strike, a fuel-control fault,
  a flameout or fuel starvation into a running engine and read what happened. The
  blade-life meter on the engine pages uses a sourced creep rule of thumb. Missions:
  Explorer *Don't Melt It*, Pilot *What Went Wrong?*, Engineer *Timed Failure Diagnosis*.
- **Explorer:** *Explore the Engine* has big START and STOP buttons and a power
  lever. The parts have friendly names ("The Squeezer (compressor)"), and the push,
  heat and fuel are shown as everyday comparisons (cars, glowing rock, buckets),
  computed from the model and sourced reference values. *Missions*: Build the Engine
  (drag the parts into place, or tap a part and then a spot; three levels), Follow the
  Air, First Flight, Don't Melt It, Pick Your Parts and Fuel for the Trip, all scored in
  stars. The *Word Book* explains every term.
- **Pilot:** *Fly the Engine* has the throttle, altitude, flight speed, hot or cold
  day, and pressure ratio. Its air flow follows the air's density (as in the Cruise
  mission), so thrust falls as you climb; the actual air flow is shown next to the
  design value. It shows live charts of temperature and pressure through
  the engine, the energy split and the data recorder, plus fuel cost and CO2 per hour
  at an adjustable fuel price. The engineer's T-s diagram is one toggle away.
  *Missions*: Takeoff, Hot Day and Cruise with plain briefings, hints and debriefs,
  Station Detective (put the scrambled readings back on the right parts), What Went
  Wrong? (diagnose a hidden failure from the readings) and the Budget Engine.
- **Free Play:** press START ENGINE and the engine spools up from idle.
  - The animated cutaway shows the engine colored by temperature, with spinning
    blades, flow particles, a combustor glow that brightens with fuel flow, and an
    exhaust plume. Its gauges follow the spool-up in real time.
  - Hover or click a station number (0, 2, 3, 4, 5, 6) for its T, P, V and definition.
  - Live charts follow the same playback as the engine:
    - T-s and P-v diagrams drawn point to point: after a change the axes are set to fit
      the old and new cycles, the old cycle stays as a ghost, and the new one is traced
      process by process at a steady pace (Replay drawing, 0.5x to 2x, and Animate
      drawing, which overrides a reduced-motion setting), while hollow dots show the
      engine's live state during the spool-up;
    - temperature and pressure through the engine;
    - where the fuel energy goes;
    - a data recorder that scrolls thrust, T4, fuel flow and air flow over the last
      30 s;
    - performance maps with a "you are here" marker (specific thrust and TSFC against
      pressure ratio, and thrust and TSFC against throttle);
    - live efficiencies.

    When a setting changes, the other charts move smoothly to the new state.
  - Move the throttle and the engine spools to the new setting. PAUSE SPOOL freezes
    the spool-up.
  - RUN TIME HISTORY plays the scripted idle -> max -> cruise run and plots it.
  - The controls are in a panel beside the engine. Below the engine are the warnings and
    tabs with the performance metrics, the zoomable T-s and P-v diagrams, the energy-flow
    (Sankey) diagram, and the station, component and conservation tables, all for the
    steady operating point.
  - SHUTDOWN stops the engine. RESET turns it off and restores every control to its
    default. *Save case* stores the setup for the Comparison Lab.
- **Missions:** six missions on the mission-select screen, which shows your best
  score and completion status for each, plus *Predict Then Verify* (hand-calculate
  T3, w_c, T5 or V6; the model checks you within 1 % and shows the worked solution),
  *Timed Failure Diagnosis* and the *Budget Engine* mission.
  - Each mission locks the controls it does not allow.
  - Start the engine, let it settle, and press SUBMIT FOR SCORING. Only the steady
    operating point is scored, against the best the engine can do (found with SciPy).
  - The debrief explains the result with your numbers. Engine Diagnosis draws a new
    random fault for each engine and gives a hint after each wrong guess.
- **Comparison Lab:** three presets (sea level vs 11 km cruise, cold-air vs two-gas,
  eta_c 0.85 vs 0.70) or your saved cases. It shows side-by-side metrics with
  absolute and percent differences, overlaid T-s diagrams, and a one-line
  explanation of the biggest difference.
- **Theory & Assumptions:** every governing equation by component (with the code
  location), the modeling assumptions, the static TSFC identity, and the quasi-steady
  spool-up note.
- **Validation:** the SPEC Section 6 checks run live, with results cached on the
  server. All nine pass. The textbook check reproduces Borgnakke & Sonntag, 10th ed.,
  Example 10.5 (the ideal static jet-propulsion cycle: 100 kPa and 288.2 K at the
  compressor inlet, r_p 10, T4 1373.2 K): T3, T5, T6, P5, the compressor work and V6
  all agree with the book within 0.13 %, against a 0.5 % tolerance that allows for
  the book's rounding and its cp of 1.004 (the model uses 1.005). The example gives
  no propulsive efficiency, so that field is marked not applicable. The numbers are
  in `analysis/textbook_case.py`, and `results/validation_report.md` has the table.
- **Glossary:** every term, with the definition for the current level and the other
  two levels' versions. Terms marked in the text show their definition on hover or
  tap.

## Editing the teaching text

All teaching text lives in `content/`, not in the code:

- `content/levels.md` holds the level cards.
- `content/<level>/*.md` holds each level's pages. A section starts at a `## key` line.
  `[[term]]` or `[[term|shown words]]` marks a glossary word, and `{name}` is a
  number the page fills in.
- `content/glossary.yaml` holds every term, with a definition for each level.

Edit the words freely. `python -m pytest tests/test_content.py` checks that every
marked term exists, and that the Explorer text reads at grade 5 or below
(Flesch-Kincaid).

Real-world numbers (masses, temperatures, fuel price, the CO2 factor) live in
`realworld/data.py`, each with its units, source, year and an approximate flag.

## Development and submission tools

`requirements-dev.txt` adds pytest and the PDF libraries to the runtime packages:

```
pip install -r requirements-dev.txt
python -m pytest                    # run the test suite
python -m analysis.validation       # rerun the SPEC Section 6 checks -> results/validation_report.md
python -m analysis.investigations   # rerun the parameter studies -> results/*.png, *.csv, investigations_summary.md
python tools/export_code_pdf.py     # build submission/source_code.pdf
python tools/flame_equilibrium.py   # regenerate realworld/flame_table.json (about 20 s)
```

The files in `results/` are committed, so the app and the report never need to
regenerate them. Rerun the two `analysis` commands after any change to the physics.

The PDF has every source file (all `.py`, `.js` and `.html` files, the requirements
files and this README), each under a file-name heading and with line numbers. Rebuild it right
before submitting so it matches the final commit.

## Deploying on Streamlit Community Cloud

1. Push the repo to GitHub.
2. On Streamlit Community Cloud, create an app from the repo: branch `main`, main
   file `app.py`.
3. Under *Advanced settings*, choose Python 3.12.

Streamlit Community Cloud installs only `requirements.txt`. The app uses no secrets
and never writes files while it runs. Generated figures and reports in `results/`
are made offline and committed.

## Project layout

```
app.py          Streamlit entry point (streamlit run app.py)
thermo/         physics only: atmosphere, gas relations, components, cycle, performance
ui/             interface code other than the entry point: tokens.py (the only place for
                interface colors and fonts), style.py (CSS), shell.py (top bar, footer),
                layout.py (card grids and panels), frontend/ (the browser components)
assets/brand/   the original K.B. Aerospace logo, never edited
game/           missions and engineering-based scoring
analysis/       validation checks, parameter investigations, reading-level check
realworld/      sourced real-world values (data.py) and labeled empirical models: take-off and
                cruise rules, creep life, combustor zones and the equilibrium flame table,
                the Budget Engine's illustrative costs, the Test Flight aircraft and flight model
content/        teaching text by level and the shared glossary
results/        generated figures, CSV data and the validation report
tools/          export_code_pdf.py (the submission PDF), flame_equilibrium.py (the flame table),
                make_brand_assets.py (logo versions and favicon, from the original logo)
tests/          pytest suite
SPEC.md         the project specification
THEORY.md       study guide for the presentation (equations, the TSFC identity, the
                Combustor Lab model, demo questions)
```

## Screenshot checklist for the report

Capture these with the app running (Engineer unless noted); `screenshots/` is
git-ignored, so keep the report's copies elsewhere.

1. The hangar: first visit (level cards), and at each level with an engine running.
2. Engineer Free Play running at full throttle: the animated cutaway with gauges.
3. The live T-s diagram mid-trace after a throttle change (ghost plus pen).
4. The station, component and conservation tables (Free Play, below the engine).
5. Validation page with every check, including the textbook comparison (Example 10.5).
6. An investigation figure from `results/` (for example the pressure-ratio sweep).
7. The Combustor Lab in normal operation, after "Go lean until blowout", and after
   "Go rich".
8. An Engineer part page showing an equation with its variable table.
9. The Failure Simulator after a bird strike ("What happened").
10. The Budget Engine tradeoff chart.
11. A mission debrief (for example Takeoff) and the Missions select screen.
12. Explorer: Explore the Engine with a focused part, and Build the Engine after a
    Test Run.
13. Pilot: Fly the Engine with the "Why?" and Brayton recipe tabs.
14. Any page at phone width (390 px).
15. Test Flight: the engine picker, the view in the air at each level, a "can't take off"
    case, the Mach limit message, a flameout and two mission debriefs.
