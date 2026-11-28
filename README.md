# Jet Engine Test Cell

An interactive turbojet test-cell simulator for AME 310 Engineering Thermodynamics
(USC, Fall 2026). The engine is modeled as a chain of steady-state steady-flow
devices (diffuser, compressor, combustor, turbine and nozzle). The physics lives in
the `thermo/` package, which is kept separate from the Streamlit interface.

- **Live app:** _(add the Streamlit Community Cloud link here)_
- **GitHub repository:** https://github.com/keenan-aero/turbojet_lab

## Python version

Developed and tested with **Python 3.12.10**. When deploying on Streamlit Community
Cloud, choose **Python 3.12** under *Advanced settings*.

Package versions used in development: numpy 2.5.5, scipy 1.18.1, pandas 3.1.1,
matplotlib 3.11.2, plotly 7.2.0, streamlit 1.67.0. `requirements.txt` gives the
minimum versions (numpy 2.0, scipy 1.13.1, pandas 2.2.2, matplotlib 3.9, plotly 5.18,
streamlit 1.37). The app was also run against exactly those minimums.

Streamlit compatibility: newer Streamlit replaced `use_container_width=True` with
`width="stretch"` and added button icons. The app checks which the installed
version supports (`ui/theme.py`), so on older versions charts still fill the page
and buttons show their text labels without icons.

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
- **Free Play:** press START ENGINE, then move the throttle or any sidebar control.
  The gauges, warnings, T-s and P-v diagrams, and the station, component and
  conservation tables update immediately. SHUTDOWN stops the engine. RESET turns the
  engine off and restores every control to its default. *Save as case* stores the
  setup for the Comparison Lab.
- **Missions, Comparison Lab, Theory & Assumptions, Validation:** arrive in Phase 5.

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

The PDF has every source file (all `.py` files, the requirements files and this
README), each under a file-name heading and with line numbers. Rebuild it right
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
