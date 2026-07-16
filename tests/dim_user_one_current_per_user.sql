select user_id, count(*)
from {{ ref('dim_user') }}
where is_current
group by user_id
having count(*) > 1