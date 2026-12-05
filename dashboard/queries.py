"""Read published CitiFlow models."""

import os

import pandas as pd
import psycopg
import streamlit as st


def read_model(query: str) -> pd.DataFrame:
    try:
        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as connection:
            connection.execute("SET TRANSACTION READ ONLY")
            connection.execute("SET LOCAL statement_timeout = '15s'")
            result = connection.execute(query)
            return pd.DataFrame(
                result.fetchall(), columns=[column.name for column in result.description]
            )
    except psycopg.Error:
        st.error("The analytical query is unavailable. Check the database and model setup.")
        st.stop()
