-- Investigations on the real DMIRS-003 snapshot.

-- A. Where do area mismatches (>10%) occur? Breakdown by survey and tenement status.
WITH a AS (
    SELECT survey_status, tenement_status, calc_area_ha,
           legal_area * CASE area_unit WHEN 'HA' THEN 1 WHEN 'KM2' THEN 100 END AS legal_ha
    FROM tenements.mining_tenement
    WHERE is_current AND area_unit IN ('HA', 'KM2') AND legal_area > 0
)
SELECT survey_status, tenement_status, count(*) AS n,
       sum((abs(calc_area_ha - legal_ha) / legal_ha > 0.10)::int) AS mismatched,
       round(100.0 * sum((abs(calc_area_ha - legal_ha) / legal_ha > 0.10)::int) / count(*), 1) AS pct
FROM a GROUP BY 1, 2 ORDER BY 1, 2;

-- B. Mismatches by tenement type (top 10).
WITH a AS (
    SELECT tenement_type, calc_area_ha,
           legal_area * CASE area_unit WHEN 'HA' THEN 1 WHEN 'KM2' THEN 100 END AS legal_ha
    FROM tenements.mining_tenement
    WHERE is_current AND area_unit IN ('HA', 'KM2') AND legal_area > 0
)
SELECT tenement_type, count(*) AS n,
       sum((abs(calc_area_ha - legal_ha) / legal_ha > 0.10)::int) AS mismatched
FROM a GROUP BY 1 ORDER BY mismatched DESC LIMIT 10;

-- C. Tenements extending east of the WA-NT border meridian (129 E).
SELECT tenement_id, tenement_type, tenement_status,
       round(ST_XMax(geom)::numeric, 5) AS xmax_deg,
       round(((ST_XMax(geom) - 129.0) * 111320 * cos(radians(ST_Y(ST_Centroid(geom)))))::numeric, 0) AS metres_east
FROM tenements.mining_tenement
WHERE is_current AND ST_XMax(geom) > 129.0
ORDER BY xmax_deg DESC LIMIT 10;
