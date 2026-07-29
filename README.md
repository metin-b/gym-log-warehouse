# Gym Log Warehouse

A data engineering project that transforms raw gym-training CSV files into an analytics-ready warehouse using Python, DuckDB, dbt, SQL, and Streamlit.

## Architecture

```text
CSV source files
    ↓
Python ingestion
    ↓
DuckDB raw tables
    ↓
dbt staging models
    ↓
Dimensions and fact table
    ↓
Analytics marts
    ↓
Streamlit dashboard
```

## Data Model

The warehouse contains:

- `dim_user` — Type 2 slowly changing dimension for bodyweight history
- `dim_exercise` — exercise attributes
- `dim_date` — calendar attributes
- `fct_sets` — one row per workout set

Analytics marts:

- `mart_monthly_volume`
- `mart_strength_progression`
- `mart_relative_strength`

Workout sets use a point-in-time join to match each set with the user's bodyweight on the workout date.

## Incremental Loading

Reference tables use full refreshes:

- `exercises`
- `users`
- `body_measurements`

The growing `workout_sets` table uses watermark-based incremental ingestion.

The loader:

- uses `logged_at` as the watermark
- prevents duplicates with `set_id`
- supports multiple rows with the same timestamp
- updates the watermark only after a successful load
- rolls back failed transactions
- records runs in `raw.pipeline_runs`

`fct_sets` is also incremental and uses dbt's `delete+insert` strategy with `set_key` as its unique key.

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

Run the pipeline:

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

- uniqueness and required fields
- foreign-key relationships
- value bounds
- SCD2 validity windows
- idempotent reruns
- incremental loading
- duplicate handling
- rollback and watermark protection

Run the Python tests:

```powershell
python -m pytest -v
```

## Validation

A full-refresh run:

- read 65,772 workout rows
- loaded 65,623 unique sets
- built all dbt models
- passed all five Python integration tests

Running the same source again inserted zero rows, confirming idempotency.

## Limitation

Because the workout source is a single CSV file, DuckDB scans the file before applying the watermark filter. A larger implementation could use partitioned files or a source database with an indexed update timestamp.
