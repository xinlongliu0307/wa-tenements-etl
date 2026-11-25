"""Load: stage into PostGIS, merge incrementally into core, verify in the database."""
from pathlib import Path

from sqlalchemy import create_engine, text

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def get_engine(cfg):
    return create_engine(cfg["database"]["url"])


def ensure_schema(engine):
    with engine.begin() as con:
        con.execute(text((SQL_DIR / "01_schema.sql").read_text()))


def load(clean, rejects, cfg, engine):
    db = cfg["database"]
    schema = db["schema"]
    clean.to_postgis(db["staging_table"], engine, schema=schema, if_exists="replace", index=False)
    if len(rejects):
        rejects.to_sql(db["rejects_table"], engine, schema=schema, if_exists="append", index=False)

    with engine.begin() as con:
        # staging geometry type from GeoPandas is generic; cast to match core table
        con.execute(text(
            f"ALTER TABLE {schema}.{db['staging_table']} "
            f"ALTER COLUMN geom TYPE geometry(MultiPolygon, {cfg['crs']['storage_epsg']}) "
            f"USING ST_Multi(geom)"))
        row = con.execute(text((SQL_DIR / "02_merge.sql").read_text())).mappings().one()
        stats = dict(row)

        core = f"{schema}.{db['core_table']}"
        stats["post_load"] = {
            "current rows in core": con.execute(text(
                f"SELECT count(*) FROM {core} WHERE is_current")).scalar(),
            "invalid geometries in core": con.execute(text(
                f"SELECT count(*) FROM {core} WHERE NOT ST_IsValid(geom)")).scalar(),
            "SRIDs in core": con.execute(text(
                f"SELECT string_agg(DISTINCT ST_SRID(geom)::text, ',') FROM {core}")).scalar(),
        }
    return stats


def log_run(engine, cfg, started_at, source, tstats, lstats):
    with engine.begin() as con:
        con.execute(text(
            f"INSERT INTO {cfg['database']['schema']}.etl_run_log "
            "(started_at, source_file, source_rows, rejected, inserted, updated, retired, unchanged) "
            "VALUES (:s, :f, :n, :r, :i, :u, :t, :c)"),
            dict(s=started_at, f=str(source), n=tstats["source_rows"], r=tstats["rejected_rows"],
                 i=lstats["inserted"], u=lstats["updated"], t=lstats["retired"], c=lstats["unchanged"]))
