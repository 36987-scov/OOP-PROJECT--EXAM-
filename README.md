# AgroClimate Advisor

CSC8101 OOP with Python project, Advent 2026 — Ojoru Lindyway Scovia (s26M19/043).

An offline-first dashboard that combines CHIRPS historical rainfall, UNMA seasonal
outlooks and crop water needs to give extension officers planting advice.

## Setup (Windows)

Create and activate a virtual environment, then install the libraries.

In PowerShell:

```powershell
py -V:3.14 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

In Command Prompt, activate with `.venv\Scripts\activate.bat` instead.

## Run the dashboard

```powershell
streamlit run app.py
```

Streamlit opens the dashboard in your browser at http://localhost:8501.

## Run the tests

```powershell
python -m pytest -v
```

## Data

The app reads two files from `data/` (see [data/README.md](data/README.md)):

| File | Contents |
|---|---|
| `chirps_monthly.csv` | Columns `district,year,month,rainfall_mm`; one row per district per month (Gulu, Lira, Mbale, Masaka; Jan 1981 – Sep 2026). See `data/README.md` for how it was made |
| `unma_outlook.txt` | One line: `above normal`, `normal` or `below normal` |

`CSVSource` checks the rainfall file before using it. A missing, empty or unreadable
file, a missing column, blank or non-numeric values, negative rainfall or a month
outside 1–12 all raise `DataSourceError` with a clear message, which the dashboard
shows instead of crashing. District names are matched ignoring case and extra spaces.

## Structure

```
app.py              Interface layer (Streamlit) — no calculations
src/exceptions.py   Custom exceptions (AgroClimateError and subclasses)
src/models.py       Location, Crop and crop subclasses
src/data_sources.py DataSource (abstract), CSVSource, OpenMeteoSource
src/analysis.py     SeasonDetector, UNMASeasonalOutlook, SuitabilityAnalyser, AdvisoryGenerator
data/               CHIRPS monthly rainfall CSV and UNMA outlook file
tests/              pytest tests for models and data sources
```

## Data sources

- CHIRPS v2.0 rainfall (Climate Hazards Center, UC Santa Barbara), retrieved as daily
  values per district through the ClimateSERV API (NASA/USAID SERVIR) and summed into months.
- UNMA seasonal outlooks (Uganda National Meteorological Authority).
- Open-Meteo forecast API (optional, when online).

## AI use declaration

I wrote the project structure and the first version of `Location`, `DataSource`,
`CSVSource`, the custom exceptions and the first three `Location` tests myself.

Parts of this project were produced with AI assistance (Claude, by Anthropic):

- Claude reviewed the code, fixed input validation in `Location` and `CSVSource`,
  corrected the latitude test, added the tests in `tests/test_data_sources.py`,
  added `.gitignore`, and updated this README.
- Claude downloaded the CHIRPS rainfall for the four districts from ClimateSERV and
  built `data/chirps_monthly.csv` (method in `data/README.md`).
- Claude wrote the district selector (Feature 1), the rainfall loading with
  error handling (Feature 2) and the monthly rainfall chart (Feature 3) in `app.py`.
- Claude also wrote a separate livestock-water study example, kept outside this
  repository, which I used to learn the OOP techniques applied here.
