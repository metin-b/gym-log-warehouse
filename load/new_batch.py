import duckdb

con = duckdb.connect("gym.duckdb")

con.execute("CREATE SCHEMA IF NOT EXISTS raw")

con.execute("""
    CREATE TABLE IF NOT EXISTS raw.watermark (
        id INTEGER PRIMARY KEY,
        last_log TIMESTAMP
    )
""")

watermark_exists = con.execute("""
    SELECT COUNT(*)
    FROM raw.watermark
    WHERE id = 1
""").fetchone()[0]

if watermark_exists == 0:
    con.execute("""
        CREATE OR REPLACE TABLE raw.workout_sets AS
        SELECT *
        FROM read_csv(
            'raw_data/raw_workout_sets.csv',
            header=true,
            all_varchar=true
        )
    """)

    con.execute("""
        INSERT INTO raw.watermark
        SELECT
            1,
            MAX(TRY_CAST(logged_at AS TIMESTAMP))
        FROM raw.workout_sets
    """)

else:
    frst = con.execute('select count(*) from raw.workout_sets').fetchone()
    con.execute("""
        INSERT INTO raw.workout_sets
        SELECT *
        FROM read_csv(
            'raw_data/raw_workout_sets.csv',
            header=true,
            all_varchar=true
        )
        WHERE TRY_CAST(logged_at AS TIMESTAMP) > (
            SELECT last_log
            FROM raw.watermark
            WHERE id = 1
        )
    """)

    con.execute("""
        UPDATE raw.watermark
        SET last_log = (
            SELECT MAX(TRY_CAST(logged_at AS TIMESTAMP))
            FROM raw.workout_sets
        )
        WHERE id = 1
    """)
    last = con.execute('select count(*) from raw.workout_sets').fetchone()
con.close()