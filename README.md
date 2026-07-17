# Gym Log Warehouse

Turns messy gym-training logs into a clean dbt star schema on DuckDB, then answers three
questions about training progress.

**Central design decision:** the *point-in-time join* — every set is attributed to the
athlete's bodyweight as it was on the day the set was performed. Bodyweight is modeled as a
Type-2 slowly-changing dimension, and each fact row joins into its correct history window.

## Stack

DuckDB · dbt-fusion · Python · Streamlit

## The three questions

| Mart | Question | Technique |
|---|---|---|
| `mart_monthly_volume` | Volume trend per muscle group | 3-month moving average |
| `mart_strength_progression` | Best-effort progress per exercise | running max (PR line) |
| `mart_relative_strength` | Strength relative to bodyweight | SCD2 point-in-time join |

## Pipeline

```
raw_data/*.csv
   ▼  load/load_raw_duckdb.py
raw          source tables, loaded as-is (all varchar)
   ▼  dbt
staging      one cleaned view per source (units, junk, dedupe)
   ▼
marts        star schema — dim_exercise, dim_date, dim_user (SCD2), fct_sets
   ▼
analytics    the three questions (window functions)
   ▼
streamlit_app.py
```

**Key facts**

- `fct_sets` grain: one row per logged set.
- `dim_user` is SCD2 on bodyweight (`valid_from` / `valid_to`).
- `fct_sets` is incremental on a `workout_date` watermark — daily runs process only new rows.

## Setup

Requires Python 3.10+ and dbt-fusion (installed separately).

```bash
git clone <repo-url> && cd gym-log
pip install -r requirements.txt
```

Create `~/.dbt/profiles.yml` (use an absolute path, or run from the project root):

```yaml
gym_log_warehouse:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: gym.duckdb
      schema: main
```

Build and run:

```bash
python load/load_raw_duckdb.py   # build raw.* from the CSVs
dbt build                        # staging → marts → analytics + tests
streamlit run streamlit_app.py   # dashboard
```

`gym.duckdb` is a build artifact (not committed) — these steps regenerate it from the CSVs,
so the project rebuilds cleanly on any machine.

## Tests & docs

```bash
dbt build          # every model + 47 data tests
dbt docs generate  # catalog + lineage graph
dbt docs serve     # browse models and the DAG
```

Quality is enforced in dbt: generic tests plus custom singular tests, including two SCD2
invariants on `dim_user` — one current version per athlete, and no overlapping validity
windows.