-- Tables are all STRING on purpose: dirty values land as text
-- instead of failing the load; staging handles cleaning.
CREATE TABLE IF NOT EXISTS GYM.RAW.EXERCISES (
  exercise_id               STRING,
  exercise_name             STRING,
  primary_muscle_group      STRING,
  secondary_muscle_groups   STRING,
  equipment                 STRING,
  movement_type             STRING,
  movement_pattern          STRING,
  training_purpose          STRING,
  typical_rep_min           STRING,
  typical_rep_max           STRING,
  difficulty_level          STRING,
  is_bodyweight             STRING
);
CREATE TABLE IF NOT EXISTS GYM.RAW.BODY_MEASUREMENTS (
  measurement_id    STRING,
  user_id           STRING,
  measurement_date  STRING,
  bodyweight        STRING,
  bodyweight_unit   STRING,
  body_fat_pct      STRING,
  waist_cm          STRING,
  sleep_hours       STRING,
  calories          STRING,
  protein_g         STRING,
  steps             STRING,
  notes             STRING
);
CREATE TABLE IF NOT EXISTS GYM.RAW.USERS (
  user_id                       STRING,
  first_name                    STRING,
  last_name                     STRING,
  email                         STRING,
  gender                        STRING,
  birth_date                    STRING,
  account_creation_date         STRING,
  country                       STRING,
  city                          STRING,
  membership_type               STRING,
  account_status                STRING,
  preferred_weight_unit         STRING,
  height_cm                     STRING,
  starting_bodyweight           STRING,
  bodyweight_unit               STRING,
  training_goal                 STRING,
  experience_level_at_signup    STRING,
  signup_source                 STRING,
  device_platform               STRING,
  app_version_at_signup         STRING
);
CREATE TABLE IF NOT EXISTS GYM.RAW.WORKOUT_SETS (
  set_id        STRING,
  session_id    STRING,
  user_id       STRING,
  exercise_id   STRING,
  workout_date  STRING,
  set_index     STRING,
  weight        STRING,
  weight_unit   STRING,
  reps          STRING,
  rpe           STRING,
  is_warmup     STRING,
  logged_at     STRING,
  notes         STRING
);
