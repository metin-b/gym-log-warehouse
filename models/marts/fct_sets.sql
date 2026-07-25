{{ config(materialized='incremental', unique_key='set_key', incremental_strategy='delete+insert') }}

with sets as (
    select 
    set_id, 
    session_id, 
    user_id, 
    exercise_id, 
    workout_date, 
    set_index, 
    weight_kg, 
    reps, 
    rpe,
    logged_at,
    notes
    from {{ ref('stg_workout_sets') }}
    {% if is_incremental() %}
    where workout_date >= (select max(workout_date) from {{ this }})
    {% endif %}
),
joined as (
    select
        s.set_id, 
        s.session_id,
        du.user_key, 
        de.exercise_key, 
        dd.date_key,
        s.workout_date, 
        s.set_index, 
        s.weight_kg, 
        s.reps, 
        s.rpe,
        s.logged_at,
        s.notes,
        du.bodyweight_kg as bodyweight_at_time_kg,
        de.is_bodyweight, 
        de.is_cardio, 
        de.is_isometric
    from sets s
    inner join {{ ref('dim_exercise') }} de on s.exercise_id = de.exercise_id
    left join {{ ref('dim_user') }} du on s.user_id = du.user_id and s.workout_date >= du.valid_from and s.workout_date <  du.valid_to
    left join {{ ref('dim_date') }} dd on s.workout_date = dd.date_day
)

select
    md5(set_id) as set_key,
    session_id, 
    user_key, 
    exercise_key, 
    date_key, 
    workout_date, 
    set_index,
    weight_kg, 
    reps, 
    rpe,
    logged_at,
    notes,
    round(case
        when is_isometric then null
        when is_bodyweight then bodyweight_at_time_kg * reps
        else weight_kg * reps
    end, 2) as volume_kg,
    round(case
        when is_isometric then null
        when is_bodyweight then bodyweight_at_time_kg * (1 + reps / 30.0)
        else weight_kg * (1 + reps / 30.0)
    end, 2) as est_1rm_kg,
    round(bodyweight_at_time_kg, 2) as bodyweight_at_time_kg,
    round(case
        when is_isometric then null
        else (case when is_bodyweight then bodyweight_at_time_kg * reps else weight_kg * reps end)
             / nullif(bodyweight_at_time_kg, 0)
    end, 4) as relative_volume,
    is_bodyweight, 
    is_cardio, 
    is_isometric
from joined