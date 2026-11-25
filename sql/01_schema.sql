-- Target schema for the mining tenement ETL.
-- core table keeps history-light SCD: current rows plus soft-retired rows.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE SCHEMA IF NOT EXISTS tenements;

CREATE TABLE IF NOT EXISTS tenements.mining_tenement (
    tenement_id      text PRIMARY KEY,
    tenement_type    text,
    survey_status    text,
    tenement_status  text,
    holder_name      text,
    grant_date       date,
    start_date       date,
    end_date         date,
    legal_area       numeric,
    area_unit        text,
    calc_area_ha     numeric,
    row_hash         text NOT NULL,
    is_current       boolean NOT NULL DEFAULT true,
    first_loaded     timestamptz NOT NULL DEFAULT now(),
    last_changed     timestamptz NOT NULL DEFAULT now(),
    retired_at       timestamptz,
    geom             geometry(MultiPolygon, 7844) NOT NULL,
    CONSTRAINT chk_geom_valid CHECK (ST_IsValid(geom)),
    CONSTRAINT chk_dates CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);

CREATE INDEX IF NOT EXISTS mining_tenement_geom_gix
    ON tenements.mining_tenement USING gist (geom);
CREATE INDEX IF NOT EXISTS mining_tenement_status_idx
    ON tenements.mining_tenement (tenement_status) WHERE is_current;

CREATE TABLE IF NOT EXISTS tenements.etl_run_log (
    run_id        bigserial PRIMARY KEY,
    started_at    timestamptz NOT NULL,
    finished_at   timestamptz NOT NULL DEFAULT now(),
    source_file   text,
    source_rows   integer,
    rejected      integer,
    inserted      integer,
    updated       integer,
    retired       integer,
    unchanged     integer
);
