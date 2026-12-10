# AgroClimate Advisor

CSC8101 OOP with Python project, Advent 2026 — Ojoru Lindyway Scovia (s26M19/043).

> **Learning reference.** This version was completed in December 2026, after the
> exam submission, with AI assistance (see the declaration below). It is kept as a
> worked reference for study. It is not the version submitted for assessment.

An offline-first dashboard that combines CHIRPS historical rainfall, the UNMA seasonal
outlook and FAO crop water needs to give extension officers planting advice.

Live dashboard: https://agroclimate-ad.streamlit.app

## What it does

For a chosen district the dashboard shows:

1. the average rainfall for each month, 1981–2026
2. the rainy seasons and whether the district has one (unimodal) or two (bimodal)
3. this season's UNMA outlook, when one has been issued for the selected season
4. a Suitable / Marginal / Unsuitable rating for maize, beans and sorghum
5. a short advisory (one SMS, at most 160 characters) for farmers

## How the advice is worked out

1. **Seasons.** Each calendar month is averaged over all years. A month is *wet* if
   its average is at least 75 mm, about half the evaporation demand in Uganda
   (the FAO length-of-growing-period idea). Each run of wet months is a season.
2. **Expected rainfall.** For each crop, the rain it would get if planted at the
   season's onset is added up for every past year (maize and sorghum 4 months,
   beans 3). With no outlook the expected value is the long-term average. With an
   outlook it is the average of the matching third of past years: *above normal*
   uses the wettest third, *below normal* the driest third.
3. **Rating.** Each crop compares the expected rain with its FAO water needs
   (maize 500–800 mm, beans 300–500, sorghum 450–650) using its own tolerance:
   sorghum copes with drought and excess rain, and beans are hurt by waterlogging.

These thresholds are simple, documented assumptions, not agronomic recommendations.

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
| `chirps_monthly.csv` | Columns `district,year,month,rainfall_mm`; one row per district per month (Gulu, Lira, Mbale, Masaka; Jan 1981 – Sep 2026) |
| `unma_outlook.txt` | A `season:` line (e.g. `Sep-Dec 2026`) and one `District: category` line per district; categories are `above normal`, `normal` or `below normal` |

`CSVSource` checks the rainfall file before using it. A missing, empty or unreadable
file, a missing column, blank or non-numeric values, negative rainfall or a month
outside 1–12 all raise `DataSourceError` with a clear message, which the dashboard
shows instead of crashing. District names are matched ignoring case and extra spaces.

## Structure

```
app.py              Interface layer (Streamlit): displays results, no calculations
src/exceptions.py   AgroClimateError and its subclasses
src/models.py       Location; Crop (abstract) with Maize, Beans and Sorghum
src/data_sources.py DataSource (abstract), CSVSource, OpenMeteoSource (not built)
src/analysis.py     Season, SeasonDetector, SeasonalRainfall, UNMASeasonalOutlook,
                    SuitabilityAnalyser, CropRating, AdvisoryGenerator
data/               CHIRPS monthly rainfall CSV and UNMA outlook file
tests/              pytest tests for models, data sources and analysis
```

## OOP principles used

- **Encapsulation:** `Location` and `Crop` keep their data in private attributes,
  exposed through properties; `Location` validates every change.
- **Abstraction:** `Crop` and `DataSource` are abstract base classes that cannot be
  created directly.
- **Inheritance:** `Maize`, `Beans` and `Sorghum` inherit from `Crop`. `CSVSource`
  inherits from `DataSource`. Every custom exception inherits from `AgroClimateError`.
- **Polymorphism:** `SuitabilityAnalyser` calls `crop.assess_suitability()` on every
  crop without knowing its type, and each crop applies its own rule.

## Data sources

- CHIRPS v2.0 rainfall (Climate Hazards Center, UC Santa Barbara), retrieved as daily
  values per district through the ClimateSERV API (NASA/USAID SERVIR) and summed into months.
- UNMA / Ministry of Water and Environment seasonal outlook, September–December 2026.
- FAO crop water needs: Brouwer & Heibloem (1986), *Irrigation Water Management:
  Irrigation Water Needs*, Training Manual No. 3.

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
- After the exam submission, Claude completed the project as a learning reference:
  the `Crop` classes (`Maize`, `Beans`, `Sorghum`), every class in `src/analysis.py`,
  `data/unma_outlook.txt` (from published reports of the outlook), the remaining
  dashboard sections and the tests in `tests/test_analysis.py` and
  `tests/test_models.py`.
- Claude also wrote a separate livestock-water study example, kept outside this
  repository, which I used to learn the OOP techniques applied here.
