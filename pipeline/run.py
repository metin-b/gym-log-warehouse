from __future__ import annotations
import argparse
import subprocess
import sys
from pathlib import Path
from load.ingestion import load_raw_data


def run_command(command: list[str]) -> None:
    print(f"\nRunning: {' '.join(command)}")

    subprocess.run(
        command,
        check=True,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the complete gym-log data pipeline.")

    parser.add_argument("--db-path", default="gym.duckdb", help="Path to the DuckDB database.")
    parser.add_argument("--raw-dir", default="raw_data", help="Directory containing source CSV files.")
    parser.add_argument("--workout-file", default=None, help="Optional workout batch CSV.")
    parser.add_argument("--full-refresh", action="store_true", help="Rebuild raw workout data and dbt models.")

    return parser.parse_args()

def main() -> None:
    args = parse_args()

    print("\n1. Loading raw data")

    result = load_raw_data(
        db_path=Path(args.db_path),
        raw_dir=Path(args.raw_dir),
        workout_file=(Path(args.workout_file) if args.workout_file else None),
        full_refresh=args.full_refresh,
    )

    print(f"Mode: {result.mode}")
    print(f"Workout rows read: {result.rows_read}")
    print(f"Workout rows inserted: {result.rows_inserted}")
    print(f"Watermark before: {result.watermark_before}")
    print(f"Watermark after: {result.watermark_after}")

    print("\n2. Running dbt")

    dbt_command = ["dbt", "build"]

    if args.full_refresh:
        dbt_command.append("--full-refresh")

    run_command(dbt_command)

    print("\n3. Running Python tests")

    run_command([sys.executable, "-m", "pytest", "-q"])

    print("\nPipeline completed successfully.")


if __name__ == "__main__":
    main()