# Gym Log Warehouse

A local data engineering project that transforms raw gym-training CSV files into an analytics-ready warehouse using Python, DuckDB, dbt, and Streamlit.

## Architecture

```text
CSV source files
    ↓
Python ingestion
    ↓
DuckDB raw tables
    ↓
dbt staging views
    ↓
Star schema
    ↓
Analytics marts
    ↓
Streamlit dashboard
```

## Data Model

The warehouse contains:

* `dim_user` — Type 2 slowly changing dimension for bodyweight history
* `dim_exercise`
* `dim_date`
* `fct_sets` — one row per logged workout set

Analytics marts include:

* `mart_monthly_volume`
* `mart_strength_progression`
* `mart_relative_strength`

Workout sets use a point-in-time join to match each set with the athlete’s bodyweight on the date of the workout.

## Incremental Loading

Small reference tables use full refreshes:

* `exercises`
* `users`
* `body_measurements`

The growing `workout_sets` table uses watermark-based incremental ingestion.

The loader:

* uses `logged_at` as the watermark
* prevents duplicates with `set_id`
* supports multiple rows sharing the same timestamp
* deduplicates repeated IDs in incoming files
* updates the watermark only after a successful load
* rolls back failed loads
* records executions in `raw.pipeline_runs`

`fct_sets` is also incremental and uses dbt’s `delete+insert` strategy with `set_key` as its unique key.

## Run the Project

Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
dbt deps
```

Run the complete pipeline:

```powershell
python -m pipeline.run
```

Run a full rebuild:

```powershell
python -m pipeline.run --full-refresh
```

Launch the dashboard:

```powershell
streamlit run streamlit_app.py
```

## Testing

The project includes dbt data tests and Python integration tests covering:

* uniqueness and required fields
* foreign-key relationships
* workout value bounds
* SCD2 validity windows
* idempotent reruns
* incremental batch loading
* duplicate handling
* rollback and watermark protection

```powershell
python -m pytest -v
```

## Validation

A clean full-refresh run:

* read 65,772 workout rows
* loaded 65,623 unique sets
* built all dbt models
* passed all five Python integration tests

Running the same source again inserted zero rows, confirming idempotency.

## Limitation

Because the source is a single CSV file, DuckDB must scan the entire file before applying the watermark filter. A production version would use partitioned files or an operational database with an indexed `updated_at` column.
