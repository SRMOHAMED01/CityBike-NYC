import streamlit as st

from components import show_data_mode
from queries import read_model


st.title("Rebalancing suggestions")
show_data_mode()
st.caption("Uses fresh inventory, this weekday and hour's historical demand, and a two-bike donor reserve.")
moves = read_model("SELECT * FROM gold.rebalancing ORDER BY bikes_to_move DESC, approximate_km",
                   timeout_seconds=45)
if moves.empty:
    st.info("No nearby mutually matched stations meet the current transfer rules.")
else:
    transfers, bikes = st.columns(2)
    transfers.metric("Suggested transfers", len(moves))
    bikes.metric("Bikes to move", int(moves["bikes_to_move"].sum()))
    st.dataframe(moves, hide_index=True)
