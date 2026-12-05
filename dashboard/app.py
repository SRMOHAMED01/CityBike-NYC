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
    columns[1].metric("Empty", int(fresh["state"].isin(["Empty", "Empty and full"]).sum()))
    columns[2].metric("Full", int(fresh["state"].isin(["Full", "Empty and full"]).sum()))
    columns[3].metric("Stale or missing", len(frame) - len(fresh))
    if frame.empty:
        st.info("Waiting for the first GBFS station and region snapshots.")
        return
    inventory = st.columns(3)
    inventory[0].metric("Known classic bikes", int((fresh["bikes"] - fresh["ebikes"]).sum()))
    inventory[1].metric("Known e-bikes", int(fresh["ebikes"].sum()))
    inventory[2].metric("Available docks", int(fresh["docks"].sum()))

    statuses = st.multiselect("State", sorted(frame["state"].unique()))
    if statuses:
        frame = frame[frame["state"].isin(statuses)]
    frame.loc[frame["stale"], "observed_minutes"] = None
    mapped = frame.dropna(subset=["lat", "lon"])
    if not mapped.empty:
        st.map(mapped, latitude="lat", longitude="lon")
    frame = frame.sort_values(["stale", "observed_minutes"], ascending=[True, False])
    st.dataframe(
        frame[["name", "region", "state", "bikes", "docks", "observed_minutes",
               "stale", "last_reported", "acquired_at"]],
        hide_index=True,
        column_config={"observed_minutes": "Observed state (min)", "stale": "Stale"},
    )


operations()
