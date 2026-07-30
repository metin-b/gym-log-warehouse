SELECT
user_id,
first_name,
last_name,
CASE
    WHEN email not like '%@%' THEN NULL
    ELSE email
END email,
CASE UPPER(TRIM(gender))
    WHEN 'M' THEN 'Male'
    WHEN 'MALE' THEN 'Male'
    WHEN 'F' THEN 'Female'
    WHEN 'FEMALE' THEN 'Female'
    ELSE NULL
END AS gender,
TRY_CAST(birth_date AS DATE) AS birth_date,
TRY_CAST(account_creation_date AS DATE) AS account_creation_date,
country,
city,
membership_type,
account_status,
preferred_weight_unit,
TRY_CAST(height_cm AS DOUBLE) AS height_cm,
CASE
    WHEN TRY_CAST(starting_bodyweight AS DOUBLE) IN (0) THEN NULL
    WHEN preferred_weight_unit = 'lb' THEN TRY_CAST(starting_bodyweight AS DOUBLE) * 0.453592
    ELSE TRY_CAST(starting_bodyweight AS DOUBLE)
END AS starting_bodyweight_kg,
training_goal,
COALESCE(NULLIF(TRIM(experience_level_at_signup), ''), 'Unknown') AS experience_level_at_signup,
signup_source,
device_platform,
app_version_at_signup
FROM (
    SELECT
    *,
    row_number() over(
        partition by user_id
        order by user_id
    ) dups
    FROM {{source('raw', 'users')}}
)t WHERE dups = 1