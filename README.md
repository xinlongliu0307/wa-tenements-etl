# WA Mining Tenements ETL into PostGIS

A small, tested Extract, Transform, Load (ETL) pipeline that takes the public **Mining Tenements (DMIRS-003)** dataset published by the WA Department of Mines, Petroleum and Exploration (DMPE), checks and cleans it, and loads it into a **PostgreSQL/PostGIS** spatial database with incremental updates and a data quality (QA) report on every run.

It is built to the pattern used for corporate spatial databases: staging table, validated core table, rejects table, change detection, and a run log.

```
 GeoPackage / FGDB / SHP            Python (GeoPandas, Shapely)                    PostGIS
 ───────────────────────     ──────────────────────────────────────     ─────────────────────────────
  DMIRS-003 snapshot   ──►   extract ─► transform ─► QA checks   ──►     stg_mining_tenement (staging)
                                 │          │            │                        │ merge (02_merge.sql)
                                 │          │            └─► reports/qa_report.md ▼
                                 │          └─► rejects ────────────────►  rej_mining_tenement
                                 └─ etl.inspect_source (profiling)         mining_tenement (core, GIST index)
                                                                           etl_run_log
```

## What each stage does

| Stage | What it does | Code |
|---|---|---|
| Profile | Lists layers, CRS, geometry types, fields, nulls and examples so the schema mapping is based on the real file | `etl/inspect_source.py` |
| Extract | Reads GeoPackage, File Geodatabase or Shapefile with `pyogrio` | `etl/extract.py` |
| Transform | Maps source fields to a documented target schema (`config.yml`); trims and standardises text; parses dates; normalises tenement IDs; checks the coordinate reference system (CRS) and reprojects to GDA2020 (EPSG:7844) if needed; repairs invalid geometry with `make_valid` and forces MultiPolygon; computes area in an equal-area projection (GDA2020 Australian Albers, EPSG:9473); builds a row hash for change detection | `etl/transform.py` |
| Reject | Records failing hard rules (missing ID, duplicate ID, missing or non-polygon geometry, end date before start date) go to a rejects table with a reason. Nothing is dropped silently | `etl/transform.py` |
| QA | Checks invalid geometry before and after repair, features outside the WA extent, unexpected status values, nulls, and computed versus legal area. A failed check stops the load | `etl/qa.py` |
| Load | Writes to a staging table, then merges into the core table in one transaction: inserts new tenements, updates changed ones (by row hash), soft-retires tenements missing from the new snapshot, leaves unchanged rows alone | `etl/load.py`, `sql/02_merge.sql` |
| Verify | Post-load checks run inside PostGIS (row counts, `ST_IsValid`, SRID) and every run is logged to `etl_run_log` | `etl/load.py` |

Database rules are enforced in the schema as well as in Python: primary key on `tenement_id`, `CHECK (ST_IsValid(geom))`, a date-order check, a typed `geometry(MultiPolygon, 7844)` column and a GIST spatial index (`sql/01_schema.sql`).

## Quick start

### 1. Environment

```bash
conda env create -f environment.yml
conda activate wa-tenements-etl
```

### 2. PostGIS

On macOS the simplest option is [Postgres.app](https://postgresapp.com/), which includes PostGIS. Then:

```bash
createdb geo
```

and set `database.url` in `config.yml`, for example `postgresql+psycopg2://localhost:5432/geo`.
Alternatively, `docker compose up -d` starts PostGIS on port 5432 using `docker-compose.yml`.

### 3. Test with synthetic data

```bash
python scripts/make_sample.py      # writes two SYNTHETIC snapshots with deliberate defects
pytest -q                          # unit tests for the transform and QA rules
python -m etl.run --source data/raw/snapshot_1.gpkg
python -m etl.run --source data/raw/snapshot_2.gpkg   # incremental update
python -m etl.run --source data/raw/snapshot_2.gpkg   # rerun: everything unchanged
python scripts/make_map.py         # reads back from PostGIS and writes reports/tenements_map.png
```

### 4. Run on the real DMPE data

1. Download **Mining Tenements (DMIRS-003)** as a GeoPackage from [data.wa.gov.au](https://catalogue.data.wa.gov.au/dataset/mining-tenements-dmirs-003) (a free SLIP account is required) and save it to `data/raw/mining_tenements.gpkg`.
2. Profile it: `python -m etl.inspect_source data/raw/mining_tenements.gpkg`
3. Edit the `columns` mapping in `config.yml` so each target field points at the real source field.
4. Run: `python -m etl.run`
5. Explore the results with `sql/03_examples.sql`, in QGIS (Layer > Add PostGIS Layers) or ArcGIS Pro (database connection to PostgreSQL).

## Results on the real DMIRS-003 snapshot

| Snapshot (extract date) | Rows | Rejected | Repaired geometries | Area mismatches > 10% | End-to-end run |
|---|---|---|---|---|---|
| 2026-11-24 | 30,608 | 0 | 0 | 390 of 20,411 comparable (1.9%) | about 3 s |

![Current mining tenements](reports/tenements_map.png)

### Finding 1. Area mismatches are driven mainly by narrow, corridor-like shapes

- Surveyed live tenements match their legal area in 99.9% of cases (5 of 7,036 differ by more than 10%), which validates the equal-area calculation.
- In unsurveyed tenements the mismatch rate falls with shape width (equivalent width 2A/P): 13.3% of miscellaneous licences and 5.6% of other types below 50 m, and about 0 to 3% from 100 m upwards.
- Miscellaneous licences are much narrower (median 124 m against 501 m). Mismatched ones are narrower still (28 m) but differ by only 0.9 ha (median), so small boundary differences become large percentages on thin shapes.
- Width does not explain everything: 258 mismatches were observed against 162 expected from width alone (ratio 1.59), all of the excess in the narrowest class (under 50 m). I tested whether it came from legal areas recorded at set values for very small titles. Legal areas do heap at round values (93 miscellaneous licences at exactly 1.0 ha against 3 at 0.9 ha and 3 at 1.1 ha), but two thirds of these map within 10% of 1 ha, they account for only 38 of the 258 mismatches, and excluding them raises the ratio to 1.73. The recording-convention explanation is therefore rejected. The remaining excess in the narrowest miscellaneous licences is flagged for the data custodian, together with six licences recorded at 0.1 ha that map at about 0.01 ha, a factor of ten that suggests a decimal-place error.

![Corridor test](reports/findings/fig1_corridor_test.png)
![Legal vs computed area](reports/findings/fig2_area_agreement.png)
![Legal-area recording test](reports/findings/fig4_legal_area_heaping.png)

### Finding 2. Datum transformation verified; three border anomalies sit in the source data

- Median shift GDA94 to GDA2020 is 1.80 m towards 33 degrees (north-north-east) across all 30,608 tenements.
- Against PROJ's conformal-only transformation, DMPE's GDA2020 product differs by a median 3.2 cm (95th percentile 15.9 cm) on the mainland, where the NTv2 distortion grid applies, and by 0.0 cm for the 12 Christmas Island tenements, outside the grid. Both results confirm the transformation described in the source metadata.
- 32 tenements drawn on the 129th meridian in GDA94 extend up to 1.0 m east in GDA2020 (median 0.9 m): a datum effect, not an error.
- Three tenements (E 8001737, E 6900535, L 8000120) already extend 51 to 134 m east of 129 degrees in the GDA94 source, on both the Northern Territory and South Australian stretches of the border. They are flagged for review against the official state boundary.

![Datum check](reports/findings/fig3_datum_check.png)

Full tables: [reports/findings/findings.md](reports/findings/findings.md).

**Datum note.** DMPE holds the geometry in GDA94. The GDA2020 product was transformed with the NTv2 conformal and distortion grid where available, and the 7-parameter conformal transformation elsewhere (source `metadata.txt`).

## Design decisions

- **Staging then merge.** The core table is never edited directly from Python. SQL does the merge in a single transaction, so a failed run leaves the core table unchanged.
- **Soft retirement instead of delete.** Tenements that disappear from a snapshot are marked `is_current = false` with `retired_at`, which keeps an audit trail.
- **Reject, don't drop.** Bad records are kept with a reason so the data custodian can fix them at source.
- **Flag, don't reject, area mismatches.** A difference between computed and legal area may be a real survey issue, so it is reported for review rather than blocked.
- **Configuration over code.** Field names, CRS, tolerances and allowed values live in `config.yml`, so the same pipeline can be pointed at another DMPE layer.

## Limitations and next steps

- Area checks only cover hectare-based tenements; graticular blocks need their own rule.
- Ready for scheduling (cron or a CI job) but not yet scheduled.
- Possible extensions: an equivalent `ogr2ogr` or FME workflow for comparison; full history tables (SCD Type 2); publishing a view to GeoServer or ArcGIS.

## Data and licence

Source data: Mining Tenements (DMIRS-003), © State of Western Australia (Department of Mines, Petroleum and Exploration), used under the Creative Commons Attribution licence stated on the dataset page. Raw data is not committed to this repository. The files in `data/raw/` produced by `scripts/make_sample.py` are synthetic.

## Author

Initial scaffold drafted with AI assistance; adaptation to the real DMPE data, debugging, analysis and interpretation by Xinlong Liu. Code licensed under MIT (see `LICENSE`).

Xinlong Liu · [GitHub](https://github.com/xinlongliu0307) · [Google Scholar](https://scholar.google.com.au/citations?user=IIbvtFUAAAAJ)
