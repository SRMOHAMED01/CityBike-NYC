import plotly.graph_objects as go
import streamlit as st

from components import show_data_mode
from queries import read_model


st.title("Demand intelligence")
show_data_mode()
stations = read_model("""
    SELECT DISTINCT board.station_id AS station_key, board.name
    FROM intermediate.station_mapping mapping
    JOIN gold.live_board board ON board.station_id = mapping.station_key
    ORDER BY board.name, station_key
""")
if stations.empty:
    st.info("Demand profiles require historical rides linked to live station metadata.")
else:
    labels = stations.set_index("station_key")["name"]
    station = st.selectbox("Station", labels.index, format_func=labels.__getitem__)
    selected = read_model("""
        SELECT weekday, hour, departures_per_hour, arrivals_per_hour, sample_hours
        FROM gold.demand_patterns WHERE station_key = %s ORDER BY weekday, hour
    """, (station,), timeout_seconds=35)
    metric = st.radio("Hourly profile", ["Departures", "Arrivals"], horizontal=True)
    rate = f"{metric.lower()}_per_hour"
    if not selected.empty:
        peak = selected.loc[selected[rate].astype(float).idxmax()]
        peak_rate, peak_time, sample = st.columns(3)
        peak_rate.metric(f"Peak average {metric.lower()} per hour", f"{peak[rate]:,.1f}")
        weekday = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][int(peak["weekday"]) - 1]
        peak_time.metric("Peak time in New York", f"{weekday} {int(peak['hour']):02d}:00")
        sample.metric("Historical hours at peak", int(peak["sample_hours"]))
    heatmap = selected.pivot(index="weekday", columns="hour", values=rate)
    heatmap = heatmap.reindex(index=range(1, 8), columns=range(24)).astype(float)
    figure = go.Figure(go.Heatmap(
        z=heatmap.to_numpy(), x=list(heatmap.columns),
        y=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        colorscale="Blues", colorbar={"title": metric},
    ))
    figure.update_layout(xaxis_title="New York hour", yaxis={"autorange": "reversed"})
    st.plotly_chart(figure)
    st.dataframe(selected[["weekday", "hour", "departures_per_hour", "arrivals_per_hour", "sample_hours"]],
                 hide_index=True)
    st.caption("Weekdays use ISO numbering, Monday as 1. Rates include zero-trip hours on observed station days.")

st.subheader("Busiest directional routes")
routes = read_model("SELECT * FROM gold.busiest_routes ORDER BY trips DESC, origin_id, destination_id LIMIT 50")
if not routes.empty:
    top = routes.iloc[0]
    st.metric("Trips on the busiest route", f"{top['trips']:,}",
              help=f"Station {top['origin_id']} to station {top['destination_id']}")
st.dataframe(routes, hide_index=True)

st.subheader("Rain and departures")
st.caption("Compares observed NYC hours by weekday and time. Associations may reflect other factors.")
weather = read_model("SELECT * FROM gold.weather_impact ORDER BY weekday, hour")
comparable = weather[(weather["rainy_hours"] > 0) & (weather["dry_hours"] > 0)]
st.metric("Comparable weekday–hour groups", len(comparable))
st.dataframe(weather, hide_index=True)
