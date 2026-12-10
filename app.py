"""Streamlit dashboard: the interface layer.

Run with:  streamlit run app.py
"""

import streamlit as st

from src.models import Location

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
