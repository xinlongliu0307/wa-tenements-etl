-- Example queries against the loaded data (run in psql, pgAdmin, QGIS DB Manager or ArcGIS Pro).

-- 1. Current tenements and total area by type and status
SELECT tenement_type, tenement_status, count(*) AS n, round(sum(calc_area_ha)) AS area_ha
FROM tenements.mining_tenement
WHERE is_current
GROUP BY 1, 2
ORDER BY 1, 2;

-- 2. Anomaly check: computed area vs legal area (hectare-based tenements only)
SELECT tenement_id, legal_area, round(calc_area_ha, 2) AS calc_area_ha,
       round(100 * (calc_area_ha - legal_area) / legal_area, 1) AS pct_diff
FROM tenements.mining_tenement
WHERE is_current AND area_unit = 'HA' AND legal_area > 0
  AND abs(calc_area_ha - legal_area) / legal_area > 0.10
ORDER BY abs(calc_area_ha - legal_area) / legal_area DESC;

-- 3. Overlapping current tenements of the same type (candidates for review)
SELECT a.tenement_id AS tenement_a, b.tenement_id AS tenement_b,
       round((ST_Area(ST_Intersection(a.geom, b.geom)::geography) / 10000)::numeric, 2) AS overlap_ha
FROM tenements.mining_tenement a
JOIN tenements.mining_tenement b
  ON a.tenement_id < b.tenement_id
 AND a.tenement_type = b.tenement_type
 AND ST_Intersects(a.geom, b.geom)
WHERE a.is_current AND b.is_current
  AND NOT ST_Touches(a.geom, b.geom);

-- 4. What changed in the most recent load?
SELECT tenement_id, tenement_status, holder_name, last_changed, is_current, retired_at
FROM tenements.mining_tenement
WHERE last_changed >= (SELECT max(started_at) FROM tenements.etl_run_log WHERE inserted + updated + retired > 0)
ORDER BY last_changed DESC;

-- 5. Pipeline history
SELECT * FROM tenements.etl_run_log ORDER BY run_id DESC;
