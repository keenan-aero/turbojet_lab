# Jet Engine Test Cell

An interactive turbojet test-cell simulator for AME 310 Engineering Thermodynamics
(USC, Fall 2026). The engine is modeled as a chain of steady-state steady-flow
devices (diffuser, compressor, combustor, turbine and nozzle). The physics lives in
the `thermo/` package, which is kept separate from the Streamlit interface.

- **Live app:** https://turbojet-test-cell.streamlit.app/
- **GitHub repository:** https://github.com/keenan-aero/turbojet_lab

## Python version

Developed and tested with **Python 3.12.10**. When deploying on Streamlit Community
Cloud, choose **Python 3.12** under *Advanced settings*.

Package versions used in development: numpy 2.5.5, scipy 1.18.1, pandas 3.1.1,
matplotlib 3.11.2, plotly 7.2.0, streamlit 1.67.0. `requirements.txt` gives the
minimum versions (numpy 2.0, scipy 1.13.1, pandas 2.2.2, matplotlib 3.9, plotly 5.18,
streamlit 1.44). The app was also run against exactly those minimums. Streamlit 1.37 to
1.43 show a spurious "Page not found" dialog when a page is opened by its URL, so
1.44 is the minimum.

Streamlit compatibility: newer Streamlit replaced `use_container_width=True` with
`width="stretch"`, added button icons, and replaced `components.v1.html` with
`st.iframe`. The app checks which the installed version supports (`ui/theme.py`,
`ui/engine_diagram.py`). On older versions, charts still fill the page, buttons show
text labels without icons, and the engine view uses a fixed-height component.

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

- **Main menu:** a card for each mode. The sidebar lists every page.
- **Free Play:** press START ENGINE and the engine spools up from idle.
  - The animated cutaway shows the engine colored by temperature, with spinning
    blades, flow particles, a combustor glow that brightens with fuel flow, and an
    exhaust plume. Its gauges follow the spool-up in real time.
  - Hover or click a station number (0, 2, 3, 4, 5, 6) for its T, P and V.
  - Move the throttle and the engine spools to the new setting. PAUSE SPOOL freezes
    the spool-up.
  - RUN TIME HISTORY plays the scripted idle -> max -> cruise run and plots it.
  - Below the engine are the warnings, the T-s and P-v diagrams, the energy-flow
    (Sankey) diagram, and the station, component and conservation tables, all for
    the steady operating point.
  - SHUTDOWN stops the engine. RESET turns it off and restores every control to its
    default. *Save as case* stores the setup for the Comparison Lab.
- **Missions:** six missions on the mission-select screen, which shows your best
  score and completion status for each.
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
  server. The textbook case shows as pending until its numbers are entered in
  `analysis/textbook_case.py`.

## Development and submission tools

`requirements-dev.txt` adds pytest and the PDF libraries to the runtime packages:

```
pip install -r requirements-dev.txt
python -m pytest                    # run the test suite
python -m analysis.validation       # rerun the SPEC Section 6 checks -> results/validation_report.md
python -m analysis.investigations   # rerun the parameter studies -> results/*.png, *.csv, investigations_summary.md
python tools/export_code_pdf.py     # build submission/source_code.pdf
```

The files in `results/` are committed, so the app and the report never need to
regenerate them. Rerun the two `analysis` commands after any change to the physics.

The PDF has every source file (all `.py` and `.js` files, the requirements files
and this README), each under a file-name heading and with line numbers. Rebuild it right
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
ui/             interface code other than the entry point
game/           missions and engineering-based scoring
analysis/       validation checks and parameter investigations
results/        generated figures, CSV data and the validation report
tools/          export_code_pdf.py, which builds the submission PDF
tests/          pytest suite
SPEC.md         the project specification
```
