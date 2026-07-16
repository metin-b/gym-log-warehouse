with sets as (
    select
        f.user_key,
        f.exercise_key,
        f.workout_date,
        f.est_1rm_kg
    from {{ ref('fct_sets') }} f
    where not f.is_cardio
      and not f.is_isometric
      and f.est_1rm_kg is not null
),
daily_best as (
    select
        du.user_id,
        s.exercise_key,
        s.workout_date,
        round(max(s.est_1rm_kg), 2) as best_est_1rm_kg
    from sets s
    join {{ ref('dim_user') }} du on s.user_key = du.user_key
    group by du.user_id, s.exercise_key, s.workout_date
)
select
    db.user_id,
    de.exercise_name,
    db.workout_date,
    db.best_est_1rm_kg,
    round(max(db.best_est_1rm_kg) over (
        partition by db.user_id, db.exercise_key
        order by db.workout_date
        rows between unbounded preceding and current row
    ), 2) as running_pr_kg
from daily_best db
join {{ ref('dim_exercise') }} de on db.exercise_key = de.exercise_key
order by db.user_id, de.exercise_name, db.workout_date