select
    md5(exercise_id) as exercise_key,
    exercise_id, 
    exercise_name, 
    primary_muscle_group, 
    equipment, 
    movement_pattern,
    (is_bodyweight = 'Yes') as is_bodyweight,
    (movement_type = 'Cardio') as is_cardio,
    (movement_type = 'Isometric') as is_isometric
from {{ ref('stg_exercises') }}