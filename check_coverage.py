import duckdb
con = duckdb.connect("gym.duckdb")
print(con.execute("""
    select count(distinct w.user_id)
    from raw.workout_sets w
    where w.user_id not in (select distinct user_id from raw.body_measurements)
""").fetchone())
