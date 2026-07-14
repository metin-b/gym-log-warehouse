select *
from {{ ref('stg_users') }}
where starting_bodyweight_kg is not null
  and (starting_bodyweight_kg < 30 or starting_bodyweight_kg > 300)