"""Streamlit dashboard for the Gym Log Warehouse."""

from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import streamlit as st

DB_PATH = Path("gym.duckdb")

st.set_page_config(page_title="Gym Log Warehouse", layout="wide")


@st.cache_resource
def get_connection() -> duckdb.DuckDBPyConnection:
    """Open a read-only connection to the warehouse."""
    return duckdb.connect(str(DB_PATH), read_only=True)


@st.cache_data
def query(sql: str, params: tuple[Any, ...] = ()) -> pd.DataFrame:
    """Run a query and return the result as a DataFrame."""
    return get_connection().execute(sql, params).fetchdf()


try:
    get_connection()
except Exception as exc:
    st.error(f"Could not open {DB_PATH}. Run the app from the project root. ({exc})")
    st.stop()

st.title("Gym Log Warehouse")
st.caption("Raw data → staging → dimensional models → analytics")

metrics = query(
    """
    select
        (select count(*) from fct_sets) as sets,
        (select round(sum(volume_kg) / 1000, 1) from fct_sets) as tonnes,
        (select count(*) from dim_exercise) as exercises,
        (
            select count(distinct user_id)
            from mart_strength_progression
        ) as users
    """
).iloc[0]

col1, col2, col3, col4 = st.columns(4)
col1.metric("Sets", f"{int(metrics['sets']):,}")
col2.metric("Volume", f"{metrics['tonnes']:,} t")
col3.metric("Exercises", f"{int(metrics['exercises']):,}")
col4.metric("Athletes", f"{int(metrics['users']):,}")

monthly_tab, progression_tab, relative_tab = st.tabs(
    ["Monthly volume", "Strength progression", "Relative strength"]
)

with monthly_tab:
    st.caption("Monthly training volume with a three-month moving average.")

    muscle_groups = query(
        """
        select distinct primary_muscle_group
        from mart_monthly_volume
        order by primary_muscle_group
        """
    )["primary_muscle_group"].tolist()

    if not muscle_groups:
        st.info("No monthly volume data is available.")
    else:
        muscle_group = st.selectbox("Muscle group", muscle_groups)
        monthly_volume = query(
            """
            select
                year_month,
                total_volume_kg,
                moving_avg
            from mart_monthly_volume
            where primary_muscle_group = ?
            order by year_month
            """,
            (muscle_group,),
        ).set_index("year_month")

        st.line_chart(monthly_volume, height=420)

with progression_tab:
    st.caption("Session-best estimated one-rep max and running personal record.")

    users = query(
        """
        select distinct user_id
        from mart_strength_progression
        order by user_id
        """
    )["user_id"].tolist()

    if not users:
        st.info("No strength progression data is available.")
    else:
        user_column, exercise_column = st.columns(2)
        selected_user = user_column.selectbox("Athlete", users, key="progression_user")

        exercises = query(
            """
            select distinct exercise_name
            from mart_strength_progression
            where user_id = ?
            order by exercise_name
            """,
            (selected_user,),
        )["exercise_name"].tolist()

        selected_exercise = exercise_column.selectbox(
            "Exercise",
            exercises,
            key="progression_exercise",
        )

        strength_progression = query(
            """
            select
                workout_date,
                best_est_1rm_kg,
                running_pr_kg
            from mart_strength_progression
            where user_id = ?
              and exercise_name = ?
            order by workout_date
            """,
            (selected_user, selected_exercise),
        ).set_index("workout_date")

        if strength_progression.empty:
            st.info("No sets are available for this selection.")
        else:
            current_pr = strength_progression["running_pr_kg"].max()
            st.metric("Current PR", f"{current_pr:g} kg")
            st.line_chart(strength_progression, height=400)

with relative_tab:
    st.caption("Monthly training volume relative to bodyweight.")

    users = query(
        """
        select distinct user_id
        from mart_relative_strength
        order by user_id
        """
    )["user_id"].tolist()

    if not users:
        st.info("No relative-strength data is available.")
    else:
        selected_user = st.selectbox("Athlete", users, key="relative_user")
        relative_strength = query(
            """
            select
                year_month,
                total_relative_volume
            from mart_relative_strength
            where user_id = ?
            order by year_month
            """,
            (selected_user,),
        ).set_index("year_month")

        st.line_chart(relative_strength, height=420)
