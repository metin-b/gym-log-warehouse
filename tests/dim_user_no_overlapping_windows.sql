select a.user_id, a.valid_from, a.valid_to
from {{ ref('dim_user') }} a
join {{ ref('dim_user') }} b
    on a.user_id = b.user_id
    and a.valid_from < b.valid_to
    and b.valid_from < a.valid_to
    and a.valid_from != b.valid_from