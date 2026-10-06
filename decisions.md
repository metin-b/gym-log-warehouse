# Decision Record

What was chosen, why, what else was considered, and when the choice would
change.

| # | Decision | In one line |
|---|---|---|
| 1 | Incremental workout load on a `logged_at` watermark | Sets arrive as soon as they're logged, so `logged_at` order is arrival order |
| 2 | Data, watermark and run status commit together; the run start is logged outside | A failed run can't half-load, and still leaves a record that it was attempted |
| 3 | `dim_user` keeps bodyweight history (SCD2) | Relative strength has to use the bodyweight on the day of the set |
| 4 | `user_key = md5(user_id \|\| '\|' \|\| valid_from)` | The same version gets the same key on every rebuild |
| 5 | `fct_sets` reprocesses from `>=` the last `logged_at`, with delete+insert | `logged_at` is minute precision, so ties are common |
| 6 | DuckDB for development, Snowflake as a second target for the same dbt models | DuckDB is free; Snowflake proves the models port |

## 1. Incremental workout load

**Decision.** `workout_sets` loads incrementally from batch CSV files. Within a
file, each `set_id` keeps its newest row by `logged_at`. Then a row is
inserted only if `logged_at >= watermark` and its `set_id` isn't already in
`raw.workout_sets`. The watermark is the largest `logged_at` loaded.

**Why.** The source is assumed to send overlapping batches: mostly new sets,
plus some already loaded. `NOT EXISTS` on `set_id` makes the repeats harmless,
and `>=` rather than `>` keeps sets that share the watermark's timestamp. The
watermark condition is there for a source that can filter at the source and
return only rows after a position. With CSV files the whole file is read
anyway, so here it saves little. Using `logged_at` as that position assumes a
set reaches the pipeline as soon as it's logged, so the order sets were logged
in is the order they arrive in. The data is synthetic, so this is a design
assumption, not something measured.

**Cost.** Two cases the load gets wrong:

- **Late sets.** A set logged before the watermark but arriving in a later file
  has a new `set_id`, so `NOT EXISTS` would admit it, but the watermark
  condition drops it, permanently. This only happens if the arrival assumption
  breaks.
- **New versions across files.** A set can get a newer version with the same
  `set_id` and a later `logged_at`, and the newest should win. That holds
  within one file. Across files, `NOT EXISTS` sees the `set_id` already loaded
  and drops the newer version, so the first version loaded is kept.
  `stg_workout_sets` can't recover it: raw holds only one version, and its
  `set_id` dedup doesn't order by `logged_at`.

**When I'd choose differently.** If sets could arrive late, I'd track a
position in arrival order (a row number or offset assigned on arrival) instead
of `logged_at`; a late set can't fall behind that. If new versions span files,
raw would append every version and staging would keep the newest by
`logged_at`, or the loader would use a `MERGE` that updates on `set_id`.

## 2. One transaction, with the run start outside it

**Decision.** `load_raw_data` writes a `running` row to `raw.pipeline_runs`
first, then opens a transaction. Reference tables, the workout insert, the
watermark update and the run's `success` status all happen inside it and
commit together. On an error the transaction rolls back, and the run row is
then marked `failed` with the error message.

**Why.** Inside the transaction, a failure between inserting rows and moving
the watermark can't leave one without the other: either both commit or
neither does. The `running` row goes outside because a rollback would erase
it: if it were inside, a failed run would leave no trace, and "failed" would
look the same as "never ran". Writing it first means every attempt is
recorded before anything can fail.

**Cost.** If the process is killed outright (`kill -9`, power loss), the
`except` block never runs. The data is still safe, since DuckDB discards a
transaction that never committed, but the run row stays `running` forever.
That row looks the same as a run that is still in progress, so the log alone
can't say whether it's dead.

**When I'd choose differently.** If runs were scheduled and monitored, I'd
treat a `running` row older than the longest normal run as failed.

## 3. Bodyweight history in `dim_user` (SCD2)

**Decision.** `dim_user` has one row per bodyweight measurement, each valid
from its measurement date until the next one (`valid_from`, `valid_to`), with
the latest open-ended at `9999-12-31`. `fct_sets` joins each set to the row
whose range contains its `workout_date`. The first row's `valid_from` is set
to `1900-01-01` instead of its real date.

**Why.** Relative metrics divide by bodyweight, so they need the bodyweight on
the day of the set. With one current bodyweight per user (Type 1), every past
set would be divided by today's weight. Someone cutting from 80 kg to 76 kg who
benched 100 kg in February and 95 kg in May held the same ratio (1.25), but
Type 1 shows 1.32 → 1.25, a decline that didn't happen, and February's number
changes every time a new weigh-in arrives.

The `1900-01-01` start covers sets logged before the first weigh-in. Without
it, those sets match no row: they stay in `fct_sets`, but with no `user_key`
and no bodyweight, so they drop out of every bodyweight-based metric. Using
the first measurement for them is a guess, but a close one, and better than
leaving them out.

**Cost.** Sets before the first weigh-in use a weight measured later; the
further apart the two are, the worse the guess. The dimension is rebuilt from
all measurements on every run, which is safe only while measurements are
never edited or deleted at the source.

**When I'd choose differently.** If no metric depended on bodyweight at the
time of the set, one current row per user would be simpler.

## 4. A hashed key for `dim_user`

**Decision.** `user_key` is `md5(user_id || '|' || cast(valid_from as varchar))`.

**Why.** `dim_user` is rebuilt from scratch on every run, but `fct_sets` is
incremental, so rows loaded earlier keep the `user_key` they were given. The
key has to come out the same on every rebuild. md5 of the same inputs always
gives the same value. A counter such as `row_number()` doesn't: one new
weigh-in for one user shifts every number after it, and old fact rows would
silently point at another user's version.

**Cost.** The key is only as stable as `valid_from`. A weigh-in added later
with an earlier date than the first one takes over the `1900-01-01` start, and
with it the key that older fact rows hold, so those rows get the wrong
bodyweight without any error. Safe while weigh-ins aren't backdated.

**When I'd choose differently.** If `fct_sets` were rebuilt in full every run,
keys would only need to be consistent within one run, and a counter would do.

## 5. `fct_sets`: `>=` plus delete+insert

**Decision.** `fct_sets` is an incremental dbt model. Each run takes the sets
with `logged_at >= max(logged_at)` already in the table, and loads them with
`delete+insert` on `set_key = md5(set_id)`: any existing row with the same key
is deleted, then the batch is inserted.

**Why.** `logged_at` is stored to the minute, so different sets often share a
timestamp (5,419 shared values in `raw_workout_sets.csv`). If one set at
18:00 is loaded and another set at 18:00 arrives after that run, `>` would
skip the second one permanently, because `18:00 > 18:00` is false. `>=`
selects it, but it also selects the set already loaded. With plain append that
set would be in the table twice; delete+insert replaces it instead, so
re-reading the boundary is harmless.

**Cost.** Every run re-reads and rewrites the sets at the last timestamp.
`logged_at` is never cast in staging, so the filter compares text, not
timestamps. It sorts correctly only while every value has the same
`YYYY-MM-DD HH:MM:SS` format; one value in another format would be compared
wrongly, with no error.

**When I'd choose differently.** If the filter used a value no two sets can
share, such as a position assigned on arrival (see §1), there would be no ties,
and `>` with plain append would be enough.

## 6. DuckDB and Snowflake

**Decision.** The pipeline runs locally on DuckDB: the Python loader (§1, §2)
and then dbt. The same dbt models also run on Snowflake, where the raw tables
are loaded in full with `PUT` and `COPY INTO`. Two models branch on
`target.type` where the SQL differs (`stg_exercises`, `dim_date`).

**Why.** DuckDB is free, so it's where the pipeline is developed and rerun.
Snowflake costs money per run; the migration's goal was to show the dbt models
run unchanged on a cloud warehouse, and both targets produced matching row
counts across every model. The incremental loader was not ported. It's written
against DuckDB's Python API, so porting it would mean a Snowflake connector,
paid compute on every test run, and a redesigned transaction, because
Snowflake commits DDL such as `CREATE OR REPLACE` immediately, which breaks
the all-or-nothing load in §2.

**Cost.** Everything in §1 and §2 exists only on DuckDB. Snowflake has no
watermark, no run log and no incremental load; each load is a full `COPY INTO`
of every file. Dialect differences have to be handled by hand in each model
that needs them.

**When I'd choose differently.** If Snowflake were the production target, the
loader would move there, with the transaction redesigned around its DDL
behaviour.
