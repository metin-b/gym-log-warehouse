with measurements as (
    select user_id, measurement_date, bodyweight_kg
    from {{ ref('stg_body__measurements') }}
    where bodyweight_kg is not null
),

versioned as (
    select
        user_id,
        measurement_date,
        bodyweight_kg,
        lead(measurement_date) over (partition by user_id order by measurement_date) as next_measurement_date,
        row_number() over (partition by user_id order by measurement_date) as version_number
    from measurements
),

windows as (
    select
        user_id,
        bodyweight_kg,
        case 
            when version_number = 1 then date '1900-01-01'
            else measurement_date
        end as valid_from,
        coalesce(next_measurement_date, date '9999-12-31') as valid_to
    from versioned
)

select
    md5(w.user_id || '|' || cast(w.valid_from as varchar)) as user_key,
    w.user_id,
    w.valid_from,
    w.valid_to,
    (w.valid_to = date '9999-12-31') as is_current,
    w.bodyweight_kg,
    u.gender,
    u.experience_level_at_signup as experience_level,
    u.training_goal,
    u.membership_type
from windows w
left join {{ ref('stg_users') }} u on w.user_id = u.user_id