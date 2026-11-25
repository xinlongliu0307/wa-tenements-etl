# QA report

- Run: 2026-11-25 23:19
- Source: `data/raw/Mining_Tenements_DMIRS_003_WA_GDA2020_Public_Geopackage/Mining_Tenements_DMIRS_003_WA_GDA2020_Public.gpkg`

| Check | Value | Result | Note |
|---|---|---|---|
| Rows extracted | 30608 | PASS |  |
| Rows rejected (see rejects table) | 0 | PASS |  |
| Source CRS | EPSG:7844 | PASS | stored as EPSG:7844 |
| Invalid geometries before repair | 0 | PASS | repaired with make_valid |
| Invalid geometries after repair | 0 | PASS |  |
| Features outside WA extent | 0 | PASS |  |
| Unexpected values in tenement_status | 0 | PASS | allowed: ['LIVE', 'PENDING'] |
| Computed vs legal area differs > 10% | 390 | PASS | 20411 comparable features; flag for review, not rejected |

## Load summary

| Inserted | Updated | Retired | Unchanged |
|---|---|---|---|
| 30608 | 0 | 0 | 0 |

## Post-load checks (in PostGIS)

- current rows in core: 30608
- invalid geometries in core: 0
- SRIDs in core: 7844
