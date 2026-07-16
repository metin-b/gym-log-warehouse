with r1 as(select
de.primary_muscle_group,
f.volume_kg,
dd.year_month
from {{ref('fct_sets')}} f
join {{ref('dim_exercise')}} de on f.exercise_key = de.exercise_key
join {{ref('dim_date')}} dd on f.date_key = dd.date_key
where not de.is_cardio)

, records as(select
year_month,
primary_muscle_group,
round(sum(volume_kg), 2) total_volume_kg
from r1
group by year_month, primary_muscle_group
order by primary_muscle_group, year_month)


select 
*,
round(avg(total_volume_kg) over(partition by primary_muscle_group order by year_month rows between 2 preceding and current row), 2) moving_avg
from records