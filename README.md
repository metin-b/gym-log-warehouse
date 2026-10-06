# Gym Log Warehouse

A data engineering project that transforms gym-training CSV files into an analytics-ready warehouse using Python, DuckDB, Snowflake, dbt, SQL, and Streamlit.

## Architecture

```text
CSV files
   ↓
Python ingestion / Snowflake stage
   ↓
DuckDB or Snowflake raw tables
   ↓
dbt staging models
   ↓
Dimensions + fact table
   ↓
Analytics marts
   ↓
Streamlit dashboard
```

## Data Model

- `dim_user` — Type 2 slowly changing dimension for bodyweight history
- `dim_exercise` — exercise attributes
- `dim_date` — calendar attributes
- `fct_sets` — one row per workout set
- `mart_monthly_volume`
- `mart_strength_progression`
- `mart_relative_strength`

Workout sets use a point-in-time join to match each set with the user's bodyweight on the workout date.

## Incremental Loading

Reference tables use full refreshes, while `workout_sets` uses `logged_at` as a watermark.

The loader prevents duplicate `set_id` values, supports rows sharing the same timestamp, updates the watermark only after a successful transaction, and records pipeline runs.

`fct_sets` is also incremental and uses `set_key` as its unique key.

## Snowflake Migration

The original DuckDB warehouse was migrated to Snowflake using:

- an internal stage
- `PUT` and `COPY INTO`
- raw tables in `GYM.RAW`
- dbt models in `GYM.ANALYTICS`

Snowflake and DuckDB produced matching row counts across all staging models, dimensions, the fact table, and analytics marts.

A repeated analytics query returned in 34 milliseconds instead of about 1.0 second because Snowflake served it from the result cache without running it. That shows caching, not a faster query.

The incremental loader, watermark and run log run on DuckDB only; on Snowflake each load is a full `COPY INTO`. Design decisions and their trade-offs are in `decisions.md`.

## Run

Install dependencies:

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
dbt deps
```

Run the DuckDB pipeline:

```powershell
python -m pipeline.run
```

Run a full DuckDB rebuild:

```powershell
python -m pipeline.run --full-refresh
```

Run dbt against Snowflake:

```powershell
dbt build --target snowflake
```

Launch the dashboard:

```powershell
streamlit run streamlit_app.py
```

Snowflake setup scripts are under:

```text
snowflake/
├── 00_setup.sql
├── 01_raw_tables.sql
└── 02_load_raw.sql
```

## Validation

- 65,772 workout rows read
- 65,623 unique sets loaded
- 11 dbt models built
- 47 dbt tests run
- 5 Python integration tests passed
- DuckDB and Snowflake outputs reconciled successfully

## Limitations

- The local DuckDB path scans the source CSV before applying the watermark filter.
- A set logged before the watermark but arriving in a later file is skipped permanently. The loader assumes sets arrive as soon as they're logged.
- A newer version of a set (same `set_id`, later `logged_at`) wins within one file, but across files the first version loaded is kept.
- `logged_at` stays text through staging, so `fct_sets`' incremental filter compares strings; it's correct only while every value uses the same format.
- If the loader process is killed outright, its `raw.pipeline_runs` row stays `running`; the data is unaffected.
- The project does not include production orchestration or automated cloud deployment.
