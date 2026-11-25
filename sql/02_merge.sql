-- Incremental merge from staging into core.
-- Inserts new tenements, updates changed ones (by row_hash),
-- and soft-retires tenements missing from the latest snapshot.
-- Returns one row of counts.

WITH
upserted AS (
    INSERT INTO tenements.mining_tenement AS t (
        tenement_id, tenement_type, survey_status, tenement_status, holder_name,
        grant_date, start_date, end_date, legal_area, area_unit, calc_area_ha,
        row_hash, geom)
    SELECT tenement_id, tenement_type, survey_status, tenement_status, holder_name,
           grant_date, start_date, end_date, legal_area, area_unit, calc_area_ha,
           row_hash, geom
    FROM tenements.stg_mining_tenement
    ON CONFLICT (tenement_id) DO UPDATE SET
        tenement_type   = EXCLUDED.tenement_type,
        survey_status   = EXCLUDED.survey_status,
        tenement_status = EXCLUDED.tenement_status,
        holder_name     = EXCLUDED.holder_name,
        grant_date      = EXCLUDED.grant_date,
        start_date      = EXCLUDED.start_date,
        end_date        = EXCLUDED.end_date,
        legal_area      = EXCLUDED.legal_area,
        area_unit       = EXCLUDED.area_unit,
        calc_area_ha    = EXCLUDED.calc_area_ha,
        row_hash        = EXCLUDED.row_hash,
        geom            = EXCLUDED.geom,
        is_current      = true,
        retired_at      = NULL,
        last_changed    = now()
    WHERE t.row_hash IS DISTINCT FROM EXCLUDED.row_hash OR NOT t.is_current
    RETURNING (xmax = 0) AS was_insert
),
retired AS (
    UPDATE tenements.mining_tenement t
    SET is_current = false, retired_at = now(), last_changed = now()
    WHERE t.is_current
      AND NOT EXISTS (SELECT 1 FROM tenements.stg_mining_tenement s
                      WHERE s.tenement_id = t.tenement_id)
    RETURNING 1
)
SELECT
    (SELECT count(*) FROM upserted WHERE was_insert)      AS inserted,
    (SELECT count(*) FROM upserted WHERE NOT was_insert)  AS updated,
    (SELECT count(*) FROM retired)                        AS retired,
    (SELECT count(*) FROM tenements.stg_mining_tenement)
      - (SELECT count(*) FROM upserted)                   AS unchanged;
