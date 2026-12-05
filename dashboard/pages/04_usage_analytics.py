import pandas as pd
import plotly.express as px
import streamlit as st

from components import show_data_mode
from queries import read_model


st.title("Usage analytics")
show_data_mode()
usage = read_model("SELECT * FROM gold.monthly_usage ORDER BY month")
if usage.empty:
    st.info("Load a historical trip archive to view usage.")
else:
    # PostgreSQL NUMERIC values arrive as Decimal; normalize chart fields to numeric floats.
    usage["electric_share"] = pd.to_numeric(usage["electric_share"], errors="coerce").astype(float)
    usage["monthly_growth"] = pd.to_numeric(usage["monthly_growth"], errors="coerce").astype(float)
    months = pd.to_datetime(usage["month"]).dt.to_period("M")
    complete_range = pd.period_range(months.min(), months.max(), freq="M")
    missing_months = complete_range.difference(pd.PeriodIndex(months))
    st.caption(
        f"Archive coverage: {months.min().strftime('%b %Y')}–{months.max().strftime('%b %Y')}; "
        f"{months.nunique()} of {len(complete_range)} months present."
    )
    if len(missing_months):
        st.warning("Missing archive months: " + ", ".join(str(month) for month in missing_months))
    latest = usage.iloc[-1]
    latest_month = pd.Timestamp(latest["month"]).strftime("%b %Y")
    growth = latest["monthly_growth"]
    trips_card, share_card = st.columns(2)
    trips_card.metric(
        f"Trips · {latest_month}", f"{latest['trips']:,}",
        delta=f"{growth:.1%} vs prior month" if pd.notna(growth) else None,
    )
    share_card.metric("E-bike share · latest month", f"{latest['electric_share']:.1%}")
    trips_chart, share_chart = st.columns(2)
    trips_chart.subheader("Monthly trips")
    trips_chart.bar_chart(usage, x="month", y="trips")
    share_chart.subheader("E-bike share")
    share = usage.assign(month=months.dt.to_timestamp()).set_index("month")
    share = share.reindex(complete_range.to_timestamp()).rename_axis("month").reset_index()
    share_figure = px.line(share, x="month", y="electric_share", markers=True,
                           labels={"month": "Month", "electric_share": "E-bike share"})
    share_figure.update_yaxes(tickformat=".0%", rangemode="tozero")
    share_chart.plotly_chart(share_figure)
    st.dataframe(usage, hide_index=True,
                 column_config={"month": st.column_config.DateColumn(format="MMM YYYY"),
                                "electric_share": st.column_config.NumberColumn(format="percent"),
                                "monthly_growth": st.column_config.NumberColumn(format="percent")})
    st.caption("Trip totals come from loaded archives. GBFS inventory changes are not completed-trip counts.")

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
