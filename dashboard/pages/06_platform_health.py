import streamlit as st

from components import show_data_mode
from queries import read_model


st.title("Platform health")
show_data_mode()
st.caption("Two batch processes and one continuous stream feed the PostgreSQL serving views.")
trips, weather, stream = st.tabs(["Trip history batch", "Weather batch", "GBFS stream"])

with trips:
    st.caption("Google Cloud Storage · dbtaquila-bikeshare-history")
    st.subheader("Active Spark publication")
    publication = read_model("SELECT * FROM gold.historical_publication_health")
    if publication.empty:
        st.info("No compact Spark publication. Usage can still use the detailed trip import.")
    else:
        st.metric("Published trips", f"{publication.iloc[0]['rows_published']:,}")
        st.dataframe(publication, hide_index=True, column_config={
            "rejection_rate": st.column_config.NumberColumn(format="percent"),
        })
        st.caption("Blank metrics indicate that the run manifest did not supply those values.")
    st.subheader("Detailed ZIP imports")
    st.caption("Archive import counts describe the detailed loader separately from Spark.")
    st.dataframe(read_model("""
        SELECT * FROM gold.trip_archive_quality ORDER BY loaded_at DESC
    """), hide_index=True, column_config={
        "rejection_rate": st.column_config.NumberColumn(format="percent"),
    })
    st.subheader("Historical station mapping")
    mapping = read_model("""
    SELECT method, count(*) AS source_station_ids
    FROM intermediate.station_mapping GROUP BY method ORDER BY method
    """)
    identifiers = mapping["source_station_ids"].sum()
    linked = mapping.loc[mapping["method"] == "short_name", "source_station_ids"].sum()
    st.metric("Historical station IDs linked to NYC", f"{linked / identifiers:.1%}" if identifiers else "N/A")
    st.dataframe(mapping, hide_index=True)

with weather:
    st.caption("Open-Meteo · hourly observations and forecasts stored separately in UTC")
    st.dataframe(read_model("""
        SELECT source, count(*) AS loaded_hours, min(hour_utc) AS first_hour,
               max(hour_utc) AS last_hour, max(acquired_at) AS last_import_at,
               count(*) FILTER (WHERE rain_mm IS NULL) AS hours_missing_rain
        FROM silver.weather_hour GROUP BY source ORDER BY source
    """), hide_index=True)

with stream:
    st.caption("Citi Bike GBFS · station status, station information and regions")
    live = read_model("""
        SELECT count(*) AS stations, count(*) FILTER (WHERE NOT stale) AS fresh
        FROM gold.live_board
    """).iloc[0]
    st.metric("Fresh NYC stations", f"{live['fresh']:,} / {live['stations']:,}")
    st.dataframe(read_model("""
        SELECT *, extract(epoch FROM now() - last_acquired_at) AS last_snapshot_age_seconds,
               rejected_rows::numeric / nullif(accepted_rows + rejected_rows, 0) AS rejection_rate
        FROM gold.platform_health ORDER BY endpoint
    """), hide_index=True, column_config={
        "rejection_rate": st.column_config.NumberColumn(format="percent"),
    })
    st.caption("Snapshot counts reflect completed database processing. P95 covers the last 24 hours.")
