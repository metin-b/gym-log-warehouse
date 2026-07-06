# Gym Log Warehouse

A local data warehouse project that turns raw gym workout logs into cleaned, tested, analytics-ready tables.

The project starts with CSV files for users, exercises, body measurements, and workout sets. Python loads the raw files into DuckDB, and dbt is used to clean, test, and model the data into staging, mart, and analytics layers.

The main analysis goal is to track workout volume, strength progression, and relative strength over time. A key modeling challenge is connecting each workout set to the user's bodyweight at the time of the workout, rather than using only their latest bodyweight.

## Tech Stack

* Python
* DuckDB
* dbt
* SQL
* Snowflake
* Streamlit

## Project Structure

```text
raw_data/   Raw CSV files
load/       Scripts for loading raw data
models/     dbt models for staging, marts, and analytics
tests/      dbt tests
docs/       Project documentation
```

## Current Status

Initial project skeleton and local DuckDB setup.
