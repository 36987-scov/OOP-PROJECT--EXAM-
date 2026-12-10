"""Streamlit dashboard: the interface layer.

Run with:  streamlit run app.py
"""

from pathlib import Path

import streamlit as st

from src.data_sources import CSVSource
from src.exceptions import AgroClimateError
from src.models import Location

DATA_FILE = Path(__file__).parent / "data" / "chirps_monthly.csv"

DISTRICTS = {
    "Gulu": (2.78, 32.30),
    "Lira": (2.25, 32.90),
    "Mbale": (1.08, 34.18),
    "Masaka": (-0.33, 31.73),
}

st.title("AgroClimate Advisor")
st.caption("Planting advice for extension officers in Uganda")

district = st.selectbox("Choose a district", list(DISTRICTS))
latitude, longitude = DISTRICTS[district]
location = Location(district, latitude, longitude)

st.write(location)

try:
    rainfall = CSVSource(DATA_FILE).fetch_rainfall(location)
except AgroClimateError as err:
    st.error(f"Could not load the rainfall: {err}")
    st.stop()

st.write(f"Loaded {len(rainfall)} months of rainfall")

st.subheader("Average monthly rainfall (mm)")
monthly = rainfall.groupby("month")["rainfall_mm"].mean()
st.bar_chart(monthly)
