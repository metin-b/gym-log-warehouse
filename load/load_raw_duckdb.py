import duckdb

con = duckdb.connect("gym.duckdb")

con.execute("CREATE SCHEMA IF NOT EXISTS raw;")

tables = ['exercises', 'users', 'workout_sets', 'body_measurements']
for name in tables:
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.{name} AS
        SELECT * FROM read_csv('raw_data/raw_{name}.csv', all_varchar=true, header=true);
    """)
    # fetch + print (confirmation)
    count = con.execute(f"SELECT count(*) FROM raw.{name}").fetchone()[0]
    print(f"raw.{name}: {count} rows")

con.close()