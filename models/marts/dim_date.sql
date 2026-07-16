with dates as (
    select cast(d as date) as date_day
    from generate_series(
        (select min(workout_date) from {{ ref('stg_workout_sets') }}),
        (select max(workout_date) from {{ ref('stg_workout_sets') }}),
        interval '1 day'
    ) as t(d)
)
select
    cast(strftime(date_day, '%Y%m%d') as int) as date_key,
    date_day,
    extract(year from date_day) as year,
    extract(month from date_day) as month,
    strftime(date_day, '%Y-%m') as year_month,
    extract(week from date_day) as iso_week,
    (extract(dow from date_day) in (0, 6)) as is_weekend
from dates