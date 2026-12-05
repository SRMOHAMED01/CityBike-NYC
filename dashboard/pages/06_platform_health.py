import streamlit as st

from components import show_data_mode
from queries import read_model


st.title("Platform health")
show_data_mode()
st.subheader("GBFS archive processing")
st.dataframe(read_model("""
    SELECT * FROM gold.platform_health ORDER BY endpoint
"""), hide_index=True)
st.subheader("Historical station mapping")
st.dataframe(read_model("""
    SELECT method, count(*) AS source_station_ids
    FROM intermediate.station_mapping GROUP BY method ORDER BY method
"""), hide_index=True)
st.subheader("Weather coverage")
st.dataframe(read_model("""
    SELECT source, count(*) AS loaded_hours, min(hour_utc) AS first_hour, max(hour_utc) AS last_hour
    FROM silver.weather_hour GROUP BY source ORDER BY source
"""), hide_index=True)
