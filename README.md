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

A repeated Snowflake analytics query improved from about 1.0 second to 34 milliseconds through result-cache reuse.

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
- The project does not include production orchestration or automated cloud deployment.
