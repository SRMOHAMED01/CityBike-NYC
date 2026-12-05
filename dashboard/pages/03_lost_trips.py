import streamlit as st

from components import show_data_mode
from queries import read_model


st.title("Estimated unmet rental demand")
show_data_mode()
st.caption("New York business day. Estimates use observed empty minutes and historical departure rates.")
hourly = read_model("""
    SELECT board.name, summary.station_key, sum(monitoring_minutes) AS monitoring_minutes,
           sum(summary.observed_minutes) AS observed_minutes, sum(empty_minutes) AS empty_minutes,
           sum(profiled_empty_minutes) AS profiled_empty_minutes,
           sum(estimated_lost_trips) AS estimated_lost_trips
    FROM gold.lost_trips summary JOIN gold.live_board board ON board.station_id = summary.station_key
    WHERE (hour_utc AT TIME ZONE 'America/New_York')::date =
          (now() AT TIME ZONE 'America/New_York')::date
    GROUP BY board.name, summary.station_key
    ORDER BY 7 DESC NULLS LAST
""", timeout_seconds=45)
if hourly.empty:
    st.info("There are no consecutive station observations for today.")
else:
    # PostgreSQL numeric columns can arrive as Python Decimal objects.
    estimate = hourly["estimated_lost_trips"].dropna()
    empty = hourly["empty_minutes"].sum()
    monitored = hourly["monitoring_minutes"].sum()
    metrics = st.columns(3)
    metrics[0].metric("Estimated unmet trips", f"{estimate.sum():,.1f}" if len(estimate) else "Unavailable")
    metrics[1].metric("Observation coverage", f"{hourly['observed_minutes'].sum() / monitored:.1%}")
    metrics[2].metric("Empty minutes with profile",
                      f"{hourly['profiled_empty_minutes'].sum() / empty:.1%}" if empty else "N/A")
    st.caption("Coverage targets are 95% for observation time and 95% for empty minutes with a demand profile.")
    st.dataframe(hourly, hide_index=True)
    st.caption("Coverage spans each station's first to last observation. Estimates exclude outages with no demand profile.")
