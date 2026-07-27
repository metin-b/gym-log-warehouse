from __future__ import annotations
import argparse
from pathlib import Path
from load.ingestion import load_raw_data


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load raw gym data into DuckDB.")

    parser.add_argument("--db-path", default="gym.duckdb", help="Path to the DuckDB database.")
    parser.add_argument("--raw-dir", default="raw_data", help="Directory containing the raw CSV files.")
    parser.add_argument("--workout-file", default=None, help="Optional workout CSV. Defaults to raw_workout_sets.csv.")
    parser.add_argument("--full-refresh", action="store_true", help="Rebuild raw.workout_sets and reset the watermark.")

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    result = load_raw_data(
        db_path=Path(args.db_path),
        raw_dir=Path(args.raw_dir),
        workout_file=args.workout_file,
        full_refresh=args.full_refresh,
    )

    print(f"Mode: {result.mode}")
    print(f"Workout rows read: {result.rows_read}")
    print(f"Workout rows inserted: {result.rows_inserted}")
    print(f"Watermark before: {result.watermark_before}")
    print(f"Watermark after: {result.watermark_after}")

    print("\nReference tables:")

    for table_name, row_count in result.reference_counts.items():
        print(f"  {table_name}: {row_count}")


if __name__ == "__main__":
    main()