{% if target.type == 'snowflake' %}

with bounds as (select min(workout_date) as min_date, max(workout_date) as max_date from {{ ref('stg_workout_sets') }}),

generated_dates as (
    select
        dateadd(day, seq4(), min_date)::date as date_day,
        max_date
    from bounds,
         table(generator(rowcount => 10000))
),

dates as (
    select date_day
    from generated_dates
    where date_day <= max_date
)

select
    to_number(to_char(date_day, 'YYYYMMDD')) as date_key,
    date_day,
    year(date_day) as year,
    month(date_day) as month,
    to_char(date_day, 'YYYY-MM') as year_month,
    weekiso(date_day) as iso_week,
    dayofweekiso(date_day) in (6, 7) as is_weekend
from dates

{% else %}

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

{% endif %}