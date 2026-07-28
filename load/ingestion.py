from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
import duckdb

REFERENCE_TABLES = (
    "exercises",
    "users",
    "body_measurements"
)

WORKOUT_COLUMNS = (
    "set_id",
    "session_id",
    "user_id",
    "exercise_id",
    "workout_date",
    "set_index",
    "weight",
    "weight_unit",
    "reps",
    "rpe",
    "is_warmup",
    "logged_at",
    "notes"
)

@dataclass(frozen=True)
class RawLoadResult:
    mode: str
    rows_read: int
    rows_inserted: int
    watermark_before: datetime | None
    watermark_after: datetime | None
    reference_counts: dict[str, int]


def connect_database(db_path: str | Path = "gym.duckdb") -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(db_path))


def table_exists(con: duckdb.DuckDBPyConnection, schema_name: str, table_name: str) -> bool:
    result = con.execute(f"SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = '{schema_name}' AND table_name = '{table_name}'").fetchone()
    return result[0] > 0


def ensure_raw_schema(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")


def get_row_count(con: duckdb.DuckDBPyConnection, schema_name: str, table_name: str) -> int:
    result = con.execute(f'SELECT COUNT(*) FROM "{schema_name}"."{table_name}"').fetchone()
    return result[0]


def ensure_metadata_tables(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw.watermark 
        (
            id INTEGER PRIMARY KEY,
            last_log TIMESTAMP
        )
        """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS raw.pipeline_runs 
        (
            run_id VARCHAR PRIMARY KEY,
            started_at TIMESTAMP NOT NULL,
            completed_at TIMESTAMP,
            status VARCHAR NOT NULL,
            source_file VARCHAR,
            rows_read BIGINT DEFAULT 0,
            rows_inserted BIGINT DEFAULT 0,
            watermark_before TIMESTAMP,
            watermark_after TIMESTAMP,
            error_message VARCHAR
        )
    """)


def get_watermark(con: duckdb.DuckDBPyConnection) -> datetime | None:
    result = con.execute('SELECT last_log FROM raw.watermark WHERE id = 1').fetchone()
    return None if result is None else result[0]


def start_pipeline_run(con: duckdb.DuckDBPyConnection, source_file: str, watermark_before: datetime | None) -> str:
    run_id = str(uuid.uuid4())

    con.execute(
        """
        INSERT INTO raw.pipeline_runs (run_id, started_at, status, source_file, watermark_before)
        VALUES (?, CURRENT_TIMESTAMP, 'running', ?, ?)
        """, [run_id, source_file, watermark_before],
    )

    return run_id

def complete_pipeline_run(con: duckdb.DuckDBPyConnection, run_id: str, rows_read: int, rows_inserted: int, watermark_after: datetime | None) -> None:
    con.execute(
        """
        UPDATE raw.pipeline_runs
        SET 
            completed_at = CURRENT_TIMESTAMP,
            status = 'success',
            rows_read = ?,
            rows_inserted = ?,
            watermark_after = ?
        WHERE run_id = ?
        """,
        [rows_read, rows_inserted, watermark_after, run_id]
    )

def fail_pipeline_run(con: duckdb.DuckDBPyConnection, run_id: str, error_message: str) -> None:
    con.execute(
        """
        UPDATE raw.pipeline_runs
        SET 
            completed_at = CURRENT_TIMESTAMP,
            status = 'failed',
            error_message = ?
        WHERE run_id = ?
        """, [error_message, run_id]
    )

def load_reference_tables(con: duckdb.DuckDBPyConnection, raw_dir: str | Path = "raw_data") -> dict[str, int]:
    raw_dir = Path(raw_dir)
    reference_counts = {}

    for table_name in REFERENCE_TABLES:
        source_file = raw_dir / f"raw_{table_name}.csv"

        if not source_file.exists():
            raise FileNotFoundError(f"Missing source file: {source_file}")

        con.execute(
            f"""
            CREATE OR REPLACE TABLE raw."{table_name}" AS
            SELECT *
            FROM read_csv(?, header = true, all_varchar = true)
            """, [str(source_file)],
        )

        reference_counts[table_name] = get_row_count(con,"raw", table_name)

    return reference_counts

def stage_workout_file(con: duckdb.DuckDBPyConnection, source_file: str | Path) -> int:
    source_file = Path(source_file)

    if not source_file.exists(): raise FileNotFoundError(f"Missing source file: {source_file}")

    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE incoming_workout_source AS
        SELECT *
        FROM read_csv(?, header = true, all_varchar = true)
        """, [str(source_file)]
    )

    rows_read = con.execute("SELECT COUNT(*) FROM incoming_workout_source").fetchone()[0]

    actual_columns = {row[0] for row in con.execute("DESCRIBE incoming_workout_source").fetchall()}

    missing_columns = set(WORKOUT_COLUMNS) - actual_columns

    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Missing workout columns: {missing}")

    column_list = ", ".join(f'"{column}"' for column in WORKOUT_COLUMNS)

    con.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE incoming_workout_sets AS
        SELECT {column_list}
        FROM incoming_workout_source
        QUALIFY ROW_NUMBER() OVER (PARTITION BY set_id ORDER BY TRY_CAST(logged_at AS TIMESTAMP) DESC) = 1
        """
    )

    return rows_read

def create_workout_table(con: duckdb.DuckDBPyConnection) -> int:
    column_list = ", ".join(f'"{column}"' for column in WORKOUT_COLUMNS)

    con.execute(
        f"""
        CREATE TABLE raw.workout_sets AS
        SELECT {column_list}
        FROM incoming_workout_sets
        """
    )

    return get_row_count(con, "raw","workout_sets")

def initialize_watermark(con: duckdb.DuckDBPyConnection) -> datetime | None:
    watermark = con.execute("SELECT MAX(TRY_CAST(logged_at AS TIMESTAMP)) FROM raw.workout_sets").fetchone()[0]

    con.execute(
        """
        INSERT INTO raw.watermark (id, last_log)
        VALUES (1, ?)
        ON CONFLICT (id)
        DO UPDATE SET last_log = EXCLUDED.last_log
        """, [watermark]
    )

    return watermark

def insert_incremental_workouts(con: duckdb.DuckDBPyConnection, watermark: datetime) -> int:
    column_list = ", ".join(f'"{column}"' for column in WORKOUT_COLUMNS)

    rows_before = get_row_count(con, "raw", "workout_sets")

    con.execute(
        f"""
        INSERT INTO raw.workout_sets ({column_list})
        SELECT {column_list}
        FROM incoming_workout_sets AS incoming
        WHERE TRY_CAST(incoming.logged_at AS TIMESTAMP) >= ? AND NOT EXISTS (
              SELECT 1
              FROM raw.workout_sets AS existing
              WHERE existing.set_id = incoming.set_id
        )
        """,[watermark]
    )

    rows_after = get_row_count(con, "raw", "workout_sets")

    return rows_after - rows_before

def update_watermark(con: duckdb.DuckDBPyConnection) -> datetime | None:
    watermark_after = con.execute("SELECT MAX(TRY_CAST(logged_at AS TIMESTAMP)) FROM raw.workout_sets").fetchone()[0]
    con.execute("UPDATE raw.watermark SET last_log = ? WHERE id = 1", [watermark_after])

    return watermark_after


def load_raw_data(db_path: str | Path = "gym.duckdb", raw_dir: str | Path = "raw_data", workout_file: str | Path | None = None, full_refresh: bool = False) -> RawLoadResult:
    raw_dir = Path(raw_dir)

    if workout_file is None: 
        workout_file = raw_dir / "raw_workout_sets.csv"
    else: 
        workout_file = Path(workout_file)

    con = connect_database(db_path)

    ensure_raw_schema(con)
    ensure_metadata_tables(con)

    watermark_before = get_watermark(con)

    run_id = start_pipeline_run(con, str(workout_file), watermark_before)

    try:
        con.execute("BEGIN")

        reference_counts = load_reference_tables(con, raw_dir)

        rows_read = stage_workout_file(con, workout_file)

        workout_table_exists = table_exists(con, "raw", "workout_sets")

        if full_refresh:
            con.execute("DROP TABLE IF EXISTS raw.workout_sets")

            rows_inserted = create_workout_table(con)
            watermark_after = initialize_watermark(con)
            mode = "full_refresh"

        elif not workout_table_exists:
            rows_inserted = create_workout_table(con)
            watermark_after = initialize_watermark(con)
            mode = "initial"

        else:
            if watermark_before is None:
                watermark_before = initialize_watermark(con)

            rows_inserted = insert_incremental_workouts(con, watermark_before)

            watermark_after = update_watermark(con)
            mode = "incremental"

        complete_pipeline_run(con, run_id, rows_read, rows_inserted, watermark_after)
        
        con.execute("COMMIT")

        return RawLoadResult(
            mode=mode,
            rows_read=rows_read,
            rows_inserted=rows_inserted,
            watermark_before=watermark_before,
            watermark_after=watermark_after,
            reference_counts=reference_counts,
        )

    except Exception as error:
        try:
            con.execute("ROLLBACK")
        except duckdb.TransactionException:
            pass

        fail_pipeline_run(con, run_id, str(error))
        raise
    finally:
        con.close()