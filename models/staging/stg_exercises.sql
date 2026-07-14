with records as (
    select
        *,
        row_number() over (
            partition by exercise_id
            order by case when exercise_name = trim(exercise_name) then 0 else 1 end
        ) as rn
    from {{source('raw', 'exercises')}}
    where regexp_matches(exercise_id, '^EX[0-9]{4}$')
)
select
    exercise_id,
    trim(exercise_name) as exercise_name,
    difficulty_level,
    equipment,
    is_bodyweight,
    movement_pattern,
    movement_type,
    primary_muscle_group,
    secondary_muscle_groups,
    training_purpose,
    try_cast(typical_rep_max as integer) as typical_rep_max,
    try_cast(typical_rep_min as integer) as typical_rep_min
from records
where rn = 1