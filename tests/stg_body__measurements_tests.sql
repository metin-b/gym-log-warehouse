select *
from {{ ref('stg_body__measurements') }}
where (body_fat_pct is not null and (body_fat_pct < 3 or body_fat_pct > 60))
   or (bodyweight_kg is not null and bodyweight_kg > 250)
   or measurement_date > current_date