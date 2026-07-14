select *
from {{ ref('stg_workout_sets') }}
where (reps is not null and (reps < 1 or reps > 100))
   or (weight_kg is not null and (weight_kg < 0 or weight_kg > 300))
   or (rpe is not null and (rpe < 1 or rpe > 10))
   or (set_index is not null and set_index < 1)
   or workout_date > current_date