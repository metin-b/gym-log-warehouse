"""
Run:
    pip install streamlit duckdb
    streamlit run streamlit_app.py
"""

import duckdb
import streamlit as st

DB_PATH = "gym.duckdb"

st.set_page_config(page_title="Gym Log Warehouse", layout="wide")


@st.cache_resource
def con():
    return duckdb.connect(DB_PATH, read_only=True)


@st.cache_data
def q(sql):
    return con().execute(sql).fetchdf()


try:
    con()
except Exception as e:
    st.error(f"Could not open {DB_PATH}. Run from the project root. ({e})")
    st.stop()

st.title("Gym Log Warehouse")
st.caption("raw → staging → star schema (SCD2) → analytics · DuckDB + dbt")

k = q(
    """
    select
        (select count(*) from fct_sets)                      as sets,
        (select round(sum(volume_kg)/1000,1) from fct_sets)  as tonnes,
        (select count(*) from dim_exercise)                  as exercises,
        (select count(distinct user_id) from mart_strength_progression) as users
    """
).iloc[0]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Sets", f"{int(k['sets']):,}")
c2.metric("Volume", f"{k['tonnes']:,} t")
c3.metric("Exercises", int(k["exercises"]))
c4.metric("Athletes", int(k["users"]))

tab1, tab2, tab3 = st.tabs(
    ["Monthly volume", "Strength progression", "Relative strength"]
)

# --- 1. Monthly volume + moving average ----------------------------------
with tab1:
    st.caption("Total volume per muscle group per month, with a 3-month moving average.")
    group = st.selectbox(
        "Muscle group",
        q("select distinct primary_muscle_group from mart_monthly_volume order by 1")[
            "primary_muscle_group"
        ],
    )
    df = q(
        f"""
        select year_month, total_volume_kg, moving_avg
        from mart_monthly_volume
        where primary_muscle_group = '{group}'
        order by year_month
        """
    ).set_index("year_month")
    st.line_chart(df, height=420)

# --- 2. Strength progression (running PR) --------------------------------
with tab2:
    st.caption("Session best estimated 1RM vs. the running personal record.")
    cc1, cc2 = st.columns(2)
    user = cc1.selectbox(
        "Athlete",
        q("select distinct user_id from mart_strength_progression order by 1")["user_id"],
        key="pu",
    )
    ex = cc2.selectbox(
        "Exercise",
        q(
            f"select distinct exercise_name from mart_strength_progression "
            f"where user_id='{user}' order by 1"
        )["exercise_name"],
        key="pe",
    )
    df = q(
        f"""
        select workout_date, best_est_1rm_kg, running_pr_kg
        from mart_strength_progression
        where user_id='{user}' and exercise_name='{ex}'
        order by workout_date
        """
    ).set_index("workout_date")
    if df.empty:
        st.info("No sets for this combination.")
    else:
        st.metric("Current PR", f"{df['running_pr_kg'].max():g} kg")
        st.line_chart(df, height=400)

# --- 3. Relative strength ------------------------------------------------
with tab3:
    st.caption("Volume per kg of bodyweight over time — the point-in-time SCD2 payoff.")
    user = st.selectbox(
        "Athlete",
        q("select distinct user_id from mart_relative_strength order by 1")["user_id"],
        key="ru",
    )
    df = q(
        f"""
        select year_month, total_relative_volume
        from mart_relative_strength
        where user_id='{user}'
        order by year_month
        """
    ).set_index("year_month")
    st.line_chart(df, height=420)