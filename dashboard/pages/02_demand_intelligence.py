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
    """, (station,))
    metric = st.radio("Hourly profile", ["Departures", "Arrivals"], horizontal=True)
    heatmap = selected.pivot(index="weekday", columns="hour", values=f"{metric.lower()}_per_hour")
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
st.dataframe(read_model("SELECT * FROM gold.busiest_routes ORDER BY trips DESC, origin_id, destination_id LIMIT 50"),
             hide_index=True)

st.subheader("Rain and departures")
st.caption("Compares observed NYC hours by weekday and time. Associations may reflect other factors.")
st.dataframe(read_model("SELECT * FROM gold.weather_impact ORDER BY weekday, hour"), hide_index=True)
