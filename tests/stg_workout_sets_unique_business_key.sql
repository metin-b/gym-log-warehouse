select user_id, exercise_id, workout_date, set_index, count(*) as n
from {{ ref('stg_workout_sets') }}
group by 1, 2, 3, 4
having count(*) > 1