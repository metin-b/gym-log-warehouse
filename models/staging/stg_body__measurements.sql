with records as(
select
measurement_id, 
user_id,
try_cast(measurement_date as date) measurement_date,
try_cast(bodyweight as double) bodyweight_raw,
case
    when lower(trim(bodyweight_unit)) in ('kg','kgs') then 'kg'
    when lower(trim(bodyweight_unit)) in ('lb', 'lbs') then 'lb'
    else null
end bodyweight_unit,
case
    when cast(body_fat_pct as double) between 3 and 60 then cast(body_fat_pct as double)
    else null
end body_fat_pct,
cast(sleep_hours as double) sleep_hours,
cast(calories as decimal) calories,
cast(protein_g as decimal) protein_g,
cast(steps as decimal) steps,
notes
from {{source('raw', 'body_measurements')}}
)
,r2 as(select
*,
case
    when bodyweight_unit = 'lb' then round(bodyweight_raw * 0.453592, 2)
    when bodyweight_unit = 'kg' then round(bodyweight_raw, 2)
    else null
end bodyweight_kg_pre,
row_number() over(partition by measurement_id order by measurement_date desc) dups
from records
where bodyweight_raw is not null
and measurement_date <= current_date
and measurement_date is not null
)
select
measurement_id, 
user_id, 
measurement_date,
case
    when bodyweight_kg_pre > 250 then round(bodyweight_kg_pre / 10, 2)
    else bodyweight_kg_pre
end bodyweight_kg,
bodyweight_unit, 
body_fat_pct, 
sleep_hours, 
calories, 
protein_g, 
steps, 
notes
from r2 where dups = 1