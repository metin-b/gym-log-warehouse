with sets as (
    select
        f.user_key,
        f.workout_date,
        f.relative_volume
    from {{ ref('fct_sets') }} f
    where not f.is_cardio
      and not f.is_isometric
      and f.relative_volume is not null
),
monthly as (
    select
        du.user_id,
        dd.year_month,
        round(sum(s.relative_volume), 2) as total_relative_volume
    from sets s
    join {{ ref('dim_user') }} du on s.user_key = du.user_key
    join {{ ref('dim_date') }} dd on s.workout_date = dd.date_day
    group by du.user_id, dd.year_month
)
select
    user_id,
    year_month,
    total_relative_volume
from monthly
order by user_id, year_month