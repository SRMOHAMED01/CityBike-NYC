import pandas as pd
import streamlit as st

from components import show_data_mode
from queries import read_model


st.title("Platform health")
show_data_mode()
st.caption("Operations and SLOs for the history batch, weather batch, and GBFS stream.")
trips, weather, stream = st.tabs(["Trip history batch", "Weather batch", "GBFS stream"])

with trips:
    st.caption("Google Cloud Storage · dbtaquila-bikeshare-history")
    st.subheader("Active Spark publication")
    publication = read_model("SELECT * FROM gold.historical_publication_health")
    if publication.empty:
        st.info("No compact Spark publication. The serving views currently use detailed trip rows.")
    else:
        st.metric("Published trips", f"{publication.iloc[0]['rows_published']:,}")
        st.dataframe(publication, hide_index=True, column_config={
            "rejection_rate": st.column_config.NumberColumn(format="percent"),
        })
        st.caption("Blank metrics indicate that the run manifest did not supply those values.")

    st.subheader("Detailed ZIP imports")
    imports = read_model("""
        SELECT count(*) AS archives, coalesce(sum(rows_read), 0) AS rows_read,
               coalesce(sum(rows_inserted), 0) AS rows_inserted,
               coalesce(sum(rows_rejected), 0) AS rows_rejected,
               coalesce(sum(duplicate_ride_ids), 0) AS duplicate_ride_ids,
               coalesce(sum(rows_rejected)::numeric / nullif(sum(rows_read), 0), 0) AS rejection_rate,
               max(loaded_at) AS last_loaded_at
        FROM gold.trip_archive_quality
    """).iloc[0]
    if imports["archives"]:
        cards = st.columns(5)
        cards[0].metric("ZIP archives", f"{imports['archives']:,}")
        cards[1].metric("Rows read", f"{imports['rows_read']:,}")
        cards[2].metric("Rows rejected", f"{imports['rows_rejected']:,}")
        cards[3].metric("Duplicate ride IDs", f"{imports['duplicate_ride_ids']:,}")
        cards[4].metric("Rejection rate", f"{float(imports['rejection_rate']):.1%}")
        st.caption(f"Last ZIP load: {pd.Timestamp(imports['last_loaded_at']).strftime('%Y-%m-%d %H:%M %Z')}.")
        st.dataframe(read_model("""
            SELECT * FROM gold.trip_archive_quality ORDER BY loaded_at DESC
        """), hide_index=True, column_config={
            "rejection_rate": st.column_config.NumberColumn(format="percent"),
        })
    else:
        st.info("No detailed ZIP archive has been imported yet.")

    coverage = read_model("""
        SELECT count(*) AS months, min(month) AS first_month, max(month) AS last_month,
               coalesce(sum(trips), 0) AS trips
        FROM gold.monthly_usage
    """).iloc[0]
    if coverage["months"]:
        cards = st.columns(2)
        cards[0].metric("Months with trip data", f"{coverage['months']:,}")
        cards[1].metric("Trips served", f"{coverage['trips']:,}")
        st.caption(f"Coverage: {coverage['first_month']:%b %Y}–{coverage['last_month']:%b %Y}.")

    st.subheader("Historical station mapping")
    mapping = read_model("""
    SELECT method, count(*) AS source_station_ids
    FROM intermediate.station_mapping GROUP BY method ORDER BY method
    """)
    identifiers = int(mapping["source_station_ids"].sum()) if not mapping.empty else 0
    linked = int(mapping.loc[mapping["method"] == "short_name", "source_station_ids"].sum()) if not mapping.empty else 0
    st.metric("Historical station IDs linked to NYC", f"{linked / identifiers:.1%}" if identifiers else "N/A")
    st.caption(f"{linked:,} of {identifiers:,} source IDs have a unique eligible station match.")
    st.dataframe(mapping, hide_index=True)

with weather:
    st.caption("Open-Meteo · hourly observations and forecasts stored separately in UTC")
    weather = read_model("""
        SELECT count(*) AS loaded_hours,
               count(*) FILTER (WHERE source = 'historical') AS historical_hours,
               count(*) FILTER (WHERE source = 'forecast') AS forecast_hours,
               count(*) FILTER (WHERE rain_mm IS NULL) AS missing_rain_hours,
               min(hour_utc) AS first_hour, max(hour_utc) AS last_hour,
               max(acquired_at) AS last_import_at
        FROM silver.weather_hour
    """).iloc[0]
    if weather["loaded_hours"]:
        cards = st.columns(4)
        cards[0].metric("UTC hours loaded", f"{weather['loaded_hours']:,}")
        cards[1].metric("Historical hours", f"{weather['historical_hours']:,}")
        cards[2].metric("Forecast hours", f"{weather['forecast_hours']:,}")
        cards[3].metric("Hours missing rain", f"{weather['missing_rain_hours']:,}")
        st.caption(
            f"Coverage: {weather['first_hour']:%Y-%m-%d %H:%M}–"
            f"{weather['last_hour']:%Y-%m-%d %H:%M} UTC. "
            f"Last import: {pd.Timestamp(weather['last_import_at']).strftime('%Y-%m-%d %H:%M %Z')}."
        )
    else:
        st.info("No weather hours have been loaded yet.")
    weather_sources = read_model("""
        SELECT source, count(*) AS loaded_hours, min(hour_utc) AS first_hour,
               max(hour_utc) AS last_hour, max(acquired_at) AS last_import_at,
               count(*) FILTER (WHERE rain_mm IS NULL) AS hours_missing_rain
        FROM silver.weather_hour GROUP BY source ORDER BY source
    """)
    if not weather_sources.empty:
        st.dataframe(weather_sources, hide_index=True)
        rainfall = read_model("""
            SELECT hour_utc, source, rain_mm
            FROM silver.weather_hour
            WHERE hour_utc >= now() - interval '7 days' AND rain_mm IS NOT NULL
            ORDER BY hour_utc
        """)
        if not rainfall.empty:
            rainfall["rain_mm"] = pd.to_numeric(rainfall["rain_mm"], errors="coerce").astype(float)
            chart = rainfall.pivot(index="hour_utc", columns="source", values="rain_mm")
            st.caption("Hourly rainfall (mm), past seven days and available forecast")
            st.line_chart(chart)

with stream:
    st.caption("Citi Bike GBFS · station status, station information and regions")
    live = read_model("""
        SELECT count(*) AS stations, count(*) FILTER (WHERE NOT stale) AS fresh,
               count(*) FILTER (WHERE stale) AS stale,
               count(*) FILTER (WHERE NOT stale AND state IN ('Empty', 'Empty and full')) AS empty,
               count(*) FILTER (WHERE NOT stale AND state IN ('Full', 'Empty and full')) AS full
        FROM gold.live_board
    """).iloc[0]
    cards = st.columns(4)
    cards[0].metric("NYC stations", f"{live['stations']:,}")
    cards[1].metric("Fresh stations", f"{live['fresh']:,}",
                    delta=f"{live['fresh'] / live['stations']:.1%}" if live["stations"] else None)
    cards[2].metric("Stale or missing", f"{live['stale']:,}")
    cards[3].metric("Empty / full now", f"{live['empty']:,} / {live['full']:,}")
    feeds = read_model("""
        SELECT *, extract(epoch FROM now() - last_acquired_at) AS last_snapshot_age_seconds,
               rejected_rows::numeric / nullif(accepted_rows + rejected_rows, 0) AS rejection_rate
        FROM gold.platform_health ORDER BY endpoint
    """)
    if feeds.empty:
        st.warning("No GBFS archive has been published to PostgreSQL yet.")
    else:
        status = feeds.loc[feeds["endpoint"] == "station_status"]
        objectives = [
            ("Latest station-status snapshot", "≤ 180 s", status["last_snapshot_age_seconds"], 180),
            ("Station-status publication P95 · 24 h", "≤ 10 s",
             status["processing_p95_seconds_24h"], 10),
        ]
        results = []
        for indicator, target, values, limit in objectives:
            measured = values.dropna()
            value = float(measured.iloc[0]) if not measured.empty else None
            results.append({
                "Indicator": indicator,
                "Target": target,
                "Measured": f"{value:.1f} s" if value is not None else "—",
                "Status": "No data" if value is None else "Met" if value <= limit else "Missed",
            })
        st.subheader("Live service objectives")
        st.dataframe(results, hide_index=True)
        st.dataframe(feeds, hide_index=True, column_config={
            "rejection_rate": st.column_config.NumberColumn(format="percent"),
            "processing_p95_seconds_24h": st.column_config.NumberColumn(format="%.2f"),
            "last_snapshot_age_seconds": st.column_config.NumberColumn(format="%.0f"),
        })
        timeline = read_model("""
            SELECT hour_utc, endpoint, processed_snapshots, accepted_rows, rejected_rows
            FROM gold.gbfs_hourly_activity ORDER BY hour_utc
        """)
        if not timeline.empty:
            snapshots = timeline.pivot(
                index="hour_utc", columns="endpoint", values="processed_snapshots"
            ).fillna(0)
            st.subheader("Processed feed snapshots · last 24 hours")
            st.line_chart(snapshots, y_label="Snapshots per hour")
            st.caption("Snapshot totals count committed archives. P95 measures acquisition-to-Silver publication.")
