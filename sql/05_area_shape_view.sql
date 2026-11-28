-- Area check with shape metrics, used to test the corridor hypothesis.
-- eq_width_m = 2A/P: equals the width of a long thin strip (a corridor); for a square it is half the side.
-- compactness = 4*pi*A/P^2 (Polsby-Popper): 1 for a circle, close to 0 for long thin shapes.

CREATE OR REPLACE VIEW tenements.v_area_check AS
WITH base AS (
    SELECT tenement_id, tenement_type, survey_status, tenement_status,
           (legal_area * CASE area_unit WHEN 'HA' THEN 1 WHEN 'KM2' THEN 100 END)::float8 AS legal_ha,
           calc_area_ha::float8 AS calc_ha,
           ST_Perimeter(geom::geography) AS perimeter_m,  -- geodesic, no projection needed
           ST_NumGeometries(geom) AS n_parts
    FROM tenements.mining_tenement
    WHERE is_current AND area_unit IN ('HA', 'KM2') AND legal_area > 0
)
SELECT *,
       calc_ha - legal_ha                                   AS diff_ha,
       abs(calc_ha - legal_ha)                              AS abs_diff_ha,
       (calc_ha - legal_ha) / legal_ha                      AS rel_diff,
       abs(calc_ha - legal_ha) / legal_ha > 0.10            AS mismatched,
       calc_ha > legal_ha                                   AS calc_larger,
       2 * calc_ha * 10000 / NULLIF(perimeter_m, 0)         AS eq_width_m,
       4 * pi() * calc_ha * 10000 / NULLIF(perimeter_m ^ 2, 0) AS compactness
FROM base;
