import csv
from pathlib import Path
import duckdb
from load.ingestion import WORKOUT_COLUMNS, load_raw_data

def write_csv(file_path: Path, columns: list[str] | tuple[str, ...], rows: list[dict[str, str]]) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)

    with file_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

def create_reference_files(raw_dir: Path) -> None:
    write_csv(
        raw_dir / "raw_exercises.csv",
        ["exercise_id", "exercise_name"],
        [
            {
                "exercise_id": "EX001",
                "exercise_name": "Squat",
            }
        ],
    )

    write_csv(
        raw_dir / "raw_users.csv",
        ["user_id", "user_name"],
        [
            {
                "user_id": "U001",
                "user_name": "Test User",
            }
        ],
    )

    write_csv(
        raw_dir / "raw_body_measurements.csv",
        ["measurement_id", "user_id", "measurement_date", "weight"],
        [
            {
                "measurement_id": "M001",
                "user_id": "U001",
                "measurement_date": "2026-01-01",
                "weight": "180",
            }
        ],
    )

def create_workout_row(set_id: str, logged_at: str) -> dict[str, str]:
    return {
        "set_id": set_id,
        "session_id": "SES001",
        "user_id": "U001",
        "exercise_id": "EX001",
        "workout_date": "2026-01-01",
        "set_index": "1",
        "weight": "225",
        "weight_unit": "lb",
        "reps": "5",
        "rpe": "8",
        "is_warmup": "No",
        "logged_at": logged_at,
        "notes": "",
    }

def test_initial_load_and_rerun_are_idempotent(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw_data"
    db_path = tmp_path / "test.duckdb"
    workout_file = raw_dir / "raw_workout_sets.csv"

    create_reference_files(raw_dir)

    write_csv(
        workout_file,
        WORKOUT_COLUMNS,
        [
            create_workout_row(
                "SET001",
                "2026-01-01 10:00:00",
            ),
            create_workout_row(
                "SET002",
                "2026-01-01 10:05:00",
            ),
        ],
    )

    first_result = load_raw_data(db_path=db_path, raw_dir=raw_dir)

    assert first_result.mode == "initial"
    assert first_result.rows_read == 2
    assert first_result.rows_inserted == 2

    second_result = load_raw_data(db_path=db_path, raw_dir=raw_dir)

    assert second_result.mode == "incremental"
    assert second_result.rows_read == 2
    assert second_result.rows_inserted == 0

    con = duckdb.connect(str(db_path))
    workout_count = con.execute("SELECT COUNT(*) FROM raw.workout_sets").fetchone()[0]
    successful_runs = con.execute("SELECT COUNT(*) FROM raw.pipeline_runs WHERE status = 'success'").fetchone()[0]

    con.close()

    assert workout_count == 2
    assert successful_runs == 2

def test_incremental_batch_inserts_only_new_rows(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw_data"
    db_path = tmp_path / "test.duckdb"
    initial_file = raw_dir / "raw_workout_sets.csv"
    batch_file = raw_dir / "batch.csv"

    create_reference_files(raw_dir)

    write_csv(
        initial_file,
        WORKOUT_COLUMNS,
        [
            create_workout_row(
                "SET001",
                "2026-01-01 10:00:00",
            ),
            create_workout_row(
                "SET002",
                "2026-01-01 10:05:00",
            ),
        ],
    )

    load_raw_data(db_path=db_path, raw_dir=raw_dir)

    write_csv(batch_file, WORKOUT_COLUMNS,
        [
            create_workout_row(
                "SET002",
                "2026-01-01 10:05:00",
            ),
            create_workout_row(
                "SET003",
                "2026-01-01 10:10:00",
            ),
        ],
    )

    result = load_raw_data(db_path=db_path, raw_dir=raw_dir, workout_file=batch_file)

    assert result.mode == "incremental"
    assert result.rows_read == 2
    assert result.rows_inserted == 1
    assert result.watermark_before.isoformat() == "2026-01-01T10:05:00"
    assert result.watermark_after.isoformat() == "2026-01-01T10:10:00"

    con = duckdb.connect(str(db_path))

    workout_ids = con.execute("SELECT set_id FROM raw.workout_sets ORDER BY set_id").fetchall()

    con.close()

    assert workout_ids == [("SET001",), ("SET002",), ("SET003",)]

def test_failed_batch_rolls_back_and_preserves_watermark(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw_data"
    db_path = tmp_path / "test.duckdb"
    initial_file = raw_dir / "raw_workout_sets.csv"
    bad_batch_file = raw_dir / "bad_batch.csv"

    create_reference_files(raw_dir)

    write_csv(
        initial_file,
        WORKOUT_COLUMNS,
        [
            create_workout_row(
                "SET001",
                "2026-01-01 10:00:00",
            ),
            create_workout_row(
                "SET002",
                "2026-01-01 10:05:00",
            ),
        ],
    )

    initial_result = load_raw_data(db_path=db_path, raw_dir=raw_dir)

    invalid_columns = [column for column in WORKOUT_COLUMNS if column != "logged_at"]

    bad_row = create_workout_row("SET003", "2026-01-01 10:10:00")
    bad_row.pop("logged_at")

    write_csv(bad_batch_file, invalid_columns, [bad_row])

    try:
        load_raw_data(db_path=db_path, raw_dir=raw_dir, workout_file=bad_batch_file)
        assert False, "Expected the invalid batch to fail"

    except ValueError as error:
        assert "Missing workout columns" in str(error)

    con = duckdb.connect(str(db_path))
    workout_count = con.execute("SELECT COUNT(*) FROM raw.workout_sets").fetchone()[0]
    watermark_after_failure = con.execute("SELECT last_log FROM raw.watermark WHERE id = 1").fetchone()[0]
    failed_runs = con.execute("SELECT COUNT(*) FROM raw.pipeline_runs WHERE status = 'failed'").fetchone()[0]

    con.close()

    assert workout_count == 2
    assert watermark_after_failure == initial_result.watermark_after
    assert failed_runs == 1

def test_new_row_with_same_timestamp_as_watermark_is_loaded(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw_data"
    db_path = tmp_path / "test.duckdb"
    initial_file = raw_dir / "raw_workout_sets.csv"
    batch_file = raw_dir / "same_timestamp_batch.csv"

    create_reference_files(raw_dir)

    write_csv(
        initial_file,
        WORKOUT_COLUMNS,
        [
            create_workout_row(
                "SET001",
                "2026-01-01 10:00:00",
            ),
            create_workout_row(
                "SET002",
                "2026-01-01 10:05:00",
            ),
        ],
    )

    load_raw_data(db_path=db_path,raw_dir=raw_dir)

    write_csv(
        batch_file,
        WORKOUT_COLUMNS,
        [
            create_workout_row(
                "SET003",
                "2026-01-01 10:05:00",
            ),
        ],
    )

    result = load_raw_data(db_path=db_path, raw_dir=raw_dir, workout_file=batch_file)

    assert result.rows_inserted == 1
    assert result.watermark_before.isoformat() == "2026-01-01T10:05:00"
    assert result.watermark_after.isoformat() == "2026-01-01T10:05:00"

    con = duckdb.connect(str(db_path))

    workout_ids = con.execute("SELECT set_id FROM raw.workout_sets ORDER BY set_id").fetchall()

    con.close()

    assert workout_ids == [("SET001",), ("SET002",), ("SET003",)]

def test_duplicate_set_ids_in_source_are_deduplicated(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw_data"
    db_path = tmp_path / "test.duckdb"
    workout_file = raw_dir / "raw_workout_sets.csv"

    create_reference_files(raw_dir)

    write_csv(
        workout_file,
        WORKOUT_COLUMNS,
        [
            create_workout_row(
                "SET001",
                "2026-01-01 10:00:00",
            ),
            create_workout_row(
                "SET001",
                "2026-01-01 10:05:00",
            ),
        ],
    )

    result = load_raw_data(db_path=db_path, raw_dir=raw_dir)

    assert result.rows_read == 2
    assert result.rows_inserted == 1

    con = duckdb.connect(str(db_path))
    stored_rows = con.execute("SELECT set_id, logged_at FROM raw.workout_sets").fetchall()

    con.close()

    assert stored_rows == [("SET001", "2026-01-01 10:05:00")]