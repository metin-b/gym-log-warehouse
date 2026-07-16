select *
from {{ ref('stg_users') }}
where email is not null and email not like '%@%'