import os

import pandas as pd
import psycopg
import streamlit as st

from components import show_data_mode


st.set_page_config(page_title="CitiFlow Intelligence", layout="wide")
st.title("CitiFlow Intelligence")
show_data_mode()
st.caption("NYC station operations · Citi Bike GBFS")


@st.fragment(run_every=30)
def operations():
    try:
        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as db:
            cursor = db.execute("SELECT * FROM gold.live_board ORDER BY name")
            frame = pd.DataFrame(cursor.fetchall(), columns=[col.name for col in cursor.description])
    except psycopg.Error:
        st.error("The operations database is temporarily unavailable.")
        return

    fresh = frame.loc[~frame["stale"].astype(bool)]
    columns = st.columns(4)
    columns[0].metric("Stations tracked", len(frame))
    columns[1].metric("Empty now", int(fresh["state"].isin(["Empty", "Empty and full"]).sum()))
    columns[2].metric("Full now", int(fresh["state"].isin(["Full", "Empty and full"]).sum()))
    columns[3].metric("Stale or missing", len(frame) - len(fresh))
    if frame.empty:
        st.info("Waiting for the first GBFS station and region snapshots.")
        return
    inventory = st.columns(3)
    inventory[0].metric("Known classic bikes", int((fresh["bikes"] - fresh["ebikes"]).sum()))
    inventory[1].metric("Known e-bikes", int(fresh["ebikes"].sum()))
    inventory[2].metric("Available docks", int(fresh["docks"].sum()))

    st.subheader("Find a station")
    search, state_filter = st.columns(2)
    name = search.text_input("Station name", placeholder="Search by name").strip()
    statuses = state_filter.multiselect("Station state", sorted(fresh["state"].unique()))
    include_stale = st.checkbox("Include stale or missing observations")
    if not include_stale:
        frame = fresh
    if name:
        frame = frame[frame["name"].str.contains(name, case=False, regex=False, na=False)]
    if statuses:
        frame = frame[~frame["stale"] & frame["state"].isin(statuses)]
    if frame.empty:
        st.info("No stations match these filters.")
        return
    frame = frame.assign(
        state=frame["state"].mask(frame["stale"], "Stale or missing"),
        observed_minutes=frame["observed_minutes"].mask(frame["stale"]),
    )
    st.caption(f"{len(frame):,} matching stations · refreshes every 30 seconds")
    mapped = frame.dropna(subset=["lat", "lon"])
    if not mapped.empty:
        st.map(mapped, latitude="lat", longitude="lon")
    frame = frame.sort_values(["stale", "observed_minutes"], ascending=[True, False])
    st.dataframe(
        frame[["name", "region", "state", "bikes", "docks", "observed_minutes",
               "stale", "last_reported", "acquired_at"]],
        hide_index=True,
        column_config={
            "name": "Station", "region": "Region", "state": "Current state",
            "bikes": "Last reported bikes", "docks": "Last reported docks",
            "observed_minutes": st.column_config.NumberColumn("Observed duration (min)", format="%.1f"),
            "stale": "Stale", "last_reported": "Station reported", "acquired_at": "Collected",
        },
    )


operations()
