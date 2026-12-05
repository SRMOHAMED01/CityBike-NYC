import streamlit as st

from components import show_data_mode
from queries import read_model


st.title("Usage analytics")
show_data_mode()
usage = read_model("SELECT * FROM gold.monthly_usage ORDER BY month")
if usage.empty:
    st.info("Load a historical trip archive to view usage.")
else:
    st.line_chart(usage, x="month", y=["trips", "electric_trips", "classic_trips"])
    st.dataframe(usage, hide_index=True,
                 column_config={"electric_share": st.column_config.NumberColumn(format="percent"),
                                "monthly_growth": st.column_config.NumberColumn(format="percent")})
    st.caption("Totals reflect loaded archives. The current date has no completed-trip count in GBFS.")

current = read_model("""
    SELECT sum(departures_per_hour) AS expected_departures, count(*) AS profiled_stations
    FROM gold.demand_patterns
    WHERE weekday = extract(isodow FROM now() AT TIME ZONE 'America/New_York')
      AND hour = extract(hour FROM now() AT TIME ZONE 'America/New_York')
""").iloc[0]
if current["profiled_stations"]:
    st.metric("Expected departures this New York hour", f"{current['expected_departures']:,.1f}")
    st.caption(f"Historical weekday and hour baseline across {current['profiled_stations']} linked stations.")
