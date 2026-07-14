-- Fails if any surviving email is missing an '@' — the fix should have
-- already nulled these out, this proves it.
select *
from {{ ref('stg_users') }}
where email is not null and email not like '%@%'