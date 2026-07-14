with r1 as (
    select
        set_id,
        session_id,
        user_id,
        exercise_id,
        try_cast(workout_date as date) workout_date,
        try_cast(set_index as decimal) set_index,
        try_cast(weight as double) weight_raw,
        case
            when lower(trim(weight_unit)) in ('kg','kgs', 'kilogram', 'kilograms') then 'kg'
            when lower(trim(weight_unit)) in ('lb', 'lbs', 'pound', 'pounds') then 'lb'
            else null
        end weight_unit,
        case
            when try_cast(reps as decimal) between 1 and 100 then try_cast(reps as decimal)
            else null
        end reps,
        case
            when try_cast(rpe as decimal) between 1 and 10 then try_cast(rpe as decimal)
            else null
        end rpe,
        is_warmup,
        logged_at,
        notes
    from {{source('raw', 'workout_sets')}}
),

converted as (
    select
        *,
        case
            when weight_unit = 'lb' then weight_raw * 0.453592
            when weight_unit = 'kg' then weight_raw
            else null
        end weight_kg_raw
    from r1
),

bounded as (
    select
        *,
        case
            when weight_kg_raw < 0 or weight_kg_raw > 300 then null
            else weight_kg_raw
        end weight_kg
    from converted
),

filtered as (
    select *
    from bounded
    where reps is not null
      and weight_kg is not null
      and weight_unit is not null
      and set_index is not null and set_index >= 1
      and workout_date is not null and workout_date <= current_date
),

dedup_exact as (
    select *
    from (
        select *, row_number() over(partition by set_id order by set_id) rn_exact
        from filtered
    ) t
    where rn_exact = 1
),

dedup_logical as (
    select *
    from (
        select *, row_number() over(
            partition by user_id, exercise_id, workout_date, set_index
            order by set_id
        ) rn_logical
        from dedup_exact
    ) t
    where rn_logical = 1
)

select
    set_id,
    session_id,
    user_id,
    exercise_id,
    workout_date,
    set_index,
    weight_kg,
    weight_unit,
    reps,
    rpe,
    is_warmup,
    logged_at,
    notes
from dedup_logical