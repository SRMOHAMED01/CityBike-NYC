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

st.subheader("Observed activity today")
activity = read_model("SELECT * FROM gold.today_inventory_activity").iloc[0]
if activity["comparable_intervals"]:
    st.metric("Net bike decreases across station intervals", f"{activity['net_bike_decreases']:,}")
    st.caption(
        f"{activity['comparable_intervals']:,} fresh intervals across "
        f"{activity['observed_stations']:,} stations. Inventory can move due to rider activity "
        "or operations. This indicator cannot count completed trips."
    )
else:
    st.info("No comparable live inventory intervals have been collected today.")

st.subheader("Seasonal trip reference")
seasonal = read_model("SELECT * FROM gold.seasonal_usage_reference", timeout_seconds=45).iloc[0]
if seasonal["comparable_days"]:
    st.metric("Expected departures through the last completed hour",
              f"{seasonal['expected_departures']:,.0f}")
    st.caption(f"Historical trip count from {seasonal['comparable_days']} matching weekdays "
               "in the same calendar month. The live inventory indicator uses a different measure.")
else:
    st.info("The loaded archives have no comparable seasonal trip days for the elapsed hours today.")

current = read_model("""
    SELECT sum(departures_per_hour) AS expected_departures, count(*) AS profiled_stations
    FROM gold.demand_patterns
    WHERE weekday = extract(isodow FROM now() AT TIME ZONE 'America/New_York')
      AND hour = extract(hour FROM now() AT TIME ZONE 'America/New_York')
""", timeout_seconds=45).iloc[0]
if current["profiled_stations"]:
    st.metric("Expected departures this New York hour", f"{current['expected_departures']:,.1f}")
    st.caption(f"Historical weekday and hour baseline across {current['profiled_stations']} linked stations.")
