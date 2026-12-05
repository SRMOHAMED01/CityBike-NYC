"""Display a mode banner shared by the dashboard pages."""

import os

import streamlit as st


def show_data_mode() -> None:
    if os.environ.get("CITIFLOW_DEMO") == "1":
        st.warning("Synthetic demo data")
