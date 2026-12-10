"""Streamlit dashboard: the interface layer.

This file only asks the objects in src/ for results and displays them.
All calculations live in the classes, so they can be tested without Streamlit.

Run with:  streamlit run app.py
"""

from datetime import date
from pathlib import Path

import streamlit as st

from src.analysis import (AdvisoryGenerator, SeasonalRainfall, SeasonDetector,
                          SuitabilityAnalyser, UNMASeasonalOutlook)
from src.data_sources import CSVSource
from src.exceptions import AgroClimateError, OutlookError
from src.models import Beans, Location, Maize, Sorghum

DATA_DIR = Path(__file__).parent / "data"
DATA_FILE = DATA_DIR / "chirps_monthly.csv"
OUTLOOK_FILE = DATA_DIR / "unma_outlook.txt"

DISTRICTS = {
    "Gulu": (2.78, 32.30),
    "Lira": (2.25, 32.90),
    "Mbale": (1.08, 34.18),
    "Masaka": (-0.33, 31.73),
}
CROPS = [Maize(), Beans(), Sorghum()]
RATING_ICONS = {"Suitable": "🟢 Suitable", "Marginal": "🟡 Marginal",
                "Unsuitable": "🔴 Unsuitable"}

st.set_page_config(page_title="AgroClimate Advisor", page_icon="🌱")
st.title("AgroClimate Advisor")
st.caption("Planting advice for extension officers in Uganda")

# 1. Location -----------------------------------------------------------------
district = st.selectbox("Choose a district", list(DISTRICTS))
latitude, longitude = DISTRICTS[district]
location = Location(district, latitude, longitude)

# 2. Rainfall history -----------------------------------------------------------
try:
    rainfall = CSVSource(DATA_FILE).fetch_rainfall(location)
    detector = SeasonDetector(rainfall)
except AgroClimateError as err:
    st.error(f"Could not load the rainfall: {err}")
    st.stop()

first_year, last_year = rainfall["year"].min(), rainfall["year"].max()
st.caption(f"{location.name} ({location.latitude}°, {location.longitude}°): "
           f"CHIRPS rainfall {first_year}–{last_year}, {len(rainfall)} months")

st.subheader("Average monthly rainfall (mm)")
st.bar_chart(detector.monthly_means, x_label="Month (1 = January)", y_label="mm")

# 3. Rainy seasons ------------------------------------------------------------
seasons = detector.seasons()
if not seasons:
    st.warning("No month is wet enough for rain-fed crops here.")
    st.stop()

labels = ", ".join(s.label for s in seasons)
st.subheader("Rainy seasons")
st.write(f"Pattern: **{detector.detect_regime()}** — {len(seasons)} "
         f"season{'s' if len(seasons) > 1 else ''}: {labels}")

upcoming = detector.next_season(date.today().month)
season = st.selectbox("Season to plan for", seasons, index=seasons.index(upcoming),
                      format_func=lambda s: s.label)

# 4. UNMA outlook -------------------------------------------------------------
outlook = None
try:
    unma = UNMASeasonalOutlook(OUTLOOK_FILE)
except OutlookError as err:
    st.warning(f"Outlook not available ({err}). Using the long-term average.")
else:
    if unma.covers(season):
        outlook = unma.category_for(location.name)
    if outlook:
        st.info(f"UNMA outlook for {unma.season_label}: **{outlook}** rainfall")
    else:
        st.info(f"No UNMA outlook covers the {season.label} season yet "
                f"(latest: {unma.season_label}), so the long-term average is used.")

# 5. Crop suitability ---------------------------------------------------------
try:
    analyser = SuitabilityAnalyser(CROPS, SeasonalRainfall(rainfall))
    ratings = analyser.rate_all(season, outlook)
except AgroClimateError as err:
    st.error(f"Could not rate the crops: {err}")
    st.stop()

st.subheader("Crop suitability")
st.dataframe(
    [{"Crop": r.crop.name,
      "Needs (mm)": f"{r.crop.min_water_mm:.0f}–{r.crop.max_water_mm:.0f}",
      "Months": r.crop.growing_months,
      "Expected rain (mm)": round(r.expected_mm),
      "Rating": RATING_ICONS[r.rating]} for r in ratings],
    hide_index=True,
)

# 6. Advisory -----------------------------------------------------------------
advice = AdvisoryGenerator().generate(location.name, season, ratings, outlook)
st.subheader("Advisory")
st.success(advice)
st.caption(f"{len(advice)} characters: short enough to send as one SMS.")
