CREATE TABLE IF NOT EXISTS dw.dim_gender (
    gender_key     SMALLSERIAL PRIMARY KEY,
    gender_name    TEXT NOT NULL UNIQUE,
    who_sex_code   TEXT NOT NULL UNIQUE,
    load_batch_id  BIGINT,
    loaded_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_name    TEXT NOT NULL DEFAULT 'seed'
);

CREATE TABLE IF NOT EXISTS dw.dim_workout_type (
    workout_type_key   SMALLSERIAL PRIMARY KEY,
    workout_type_name  TEXT NOT NULL UNIQUE,
    load_batch_id      BIGINT,
    loaded_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_name        TEXT NOT NULL DEFAULT 'seed'
);

CREATE TABLE IF NOT EXISTS dw.dim_experience_level (
    experience_key  SMALLSERIAL PRIMARY KEY,
    level_code      SMALLINT NOT NULL UNIQUE,
    level_name      TEXT NOT NULL,
    load_batch_id   BIGINT,
    loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_name     TEXT NOT NULL DEFAULT 'seed'
);

CREATE TABLE IF NOT EXISTS dw.dim_bmi_category (
    bmi_category_key  SMALLSERIAL PRIMARY KEY,
    category_name     TEXT NOT NULL UNIQUE,
    min_bmi           NUMERIC(5,2),
    max_bmi           NUMERIC(5,2),
    sort_order        SMALLINT NOT NULL,
    load_batch_id     BIGINT,
    loaded_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_name       TEXT NOT NULL DEFAULT 'seed'
);

CREATE TABLE IF NOT EXISTS dw.dim_indicator (
    indicator_key   SMALLSERIAL PRIMARY KEY,
    who_code        TEXT NOT NULL UNIQUE,
    indicator_name  TEXT NOT NULL,
    unit            TEXT NOT NULL,
    description     TEXT,
    load_batch_id   BIGINT,
    loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_name     TEXT NOT NULL DEFAULT 'seed'
);

CREATE TABLE IF NOT EXISTS dw.dim_country (
    country_key       SERIAL PRIMARY KEY,
    country_code      TEXT NOT NULL UNIQUE,
    country_name      TEXT,
    who_region_code   TEXT,
    who_region_name   TEXT,
    load_batch_id     BIGINT,
    loaded_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_name       TEXT NOT NULL DEFAULT 'who_gho_api'
);

CREATE TABLE IF NOT EXISTS dw.dim_member (
    member_key      INTEGER PRIMARY KEY,
    source_row_no   INTEGER NOT NULL,
    age             SMALLINT NOT NULL,
    age_group       TEXT NOT NULL,
    height_m        NUMERIC(4,2) NOT NULL,
    load_batch_id   BIGINT NOT NULL,
    loaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_name     TEXT NOT NULL DEFAULT 'gym_csv'
);
