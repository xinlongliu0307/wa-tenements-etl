"""Transform: map schema, clean attributes, check CRS, repair geometry, split rejects."""
import hashlib

import geopandas as gpd
import pandas as pd
from shapely import make_valid
from shapely.geometry import MultiPolygon, Polygon, GeometryCollection

UNIT_TO_HA = {"HA": 1.0, "HECTARES": 1.0, "KM2": 100.0, "BL": None}  # blocks: no fixed ha


def _to_multipolygon(geom):
    """Keep only polygonal parts and return a MultiPolygon (or None)."""
    if geom is None or geom.is_empty:
        return None
    if isinstance(geom, Polygon):
        return MultiPolygon([geom])
    if isinstance(geom, MultiPolygon):
        return geom
    if isinstance(geom, GeometryCollection):
        polys = []
        for g in geom.geoms:
            if isinstance(g, Polygon):
                polys.append(g)
            elif isinstance(g, MultiPolygon):
                polys.extend(g.geoms)
        return MultiPolygon(polys) if polys else None
    return None


def _row_hash(row, fields):
    parts = [str(row[f]) for f in fields] + [row["geom"].wkb_hex if row["geom"] is not None else ""]
    return hashlib.md5("|".join(parts).encode()).hexdigest()


def transform(raw, cfg):
    """Return (clean GeoDataFrame, rejects DataFrame, transform stats dict)."""
    stats = {}
    mapping = cfg["columns"]
    missing = [src for src in mapping.values() if src not in raw.columns]
    if missing:
        raise KeyError(f"Source fields not found: {missing}. Run etl.inspect_source and fix config.yml")

    # 1. Schema mapping
    gdf = raw[list(mapping.values()) + [raw.geometry.name]].rename(
        columns={src: tgt for tgt, src in mapping.items()})
    gdf = gpd.GeoDataFrame(gdf, geometry=raw.geometry.name, crs=raw.crs).rename_geometry("geom")

    # 2. CRS check / reprojection to the storage CRS
    target = cfg["crs"]["storage_epsg"]
    stats["source_crs"] = gdf.crs.to_string() if gdf.crs else "MISSING"
    if gdf.crs is None:
        raise ValueError("Source has no CRS defined; refusing to guess")
    if gdf.crs.to_epsg() != target:
        gdf = gdf.to_crs(epsg=target)
    stats["storage_crs"] = f"EPSG:{target}"

    # 3. Attribute cleaning
    for col in gdf.columns.drop("geom"):
        if gdf[col].dtype == object or pd.api.types.is_string_dtype(gdf[col]):
            gdf[col] = gdf[col].astype("string").str.strip().replace("", pd.NA)
    key = cfg["key"]
    gdf[key] = gdf[key].astype("string").str.strip().str.upper().str.replace(r"\s+", " ", regex=True)
    for col in cfg.get("date_fields", []):
        gdf[col] = pd.to_datetime(gdf[col], errors="coerce").dt.date
    gdf["legal_area"] = pd.to_numeric(gdf["legal_area"], errors="coerce")
    gdf["area_unit"] = gdf["area_unit"].str.upper().str.rstrip(".")  # source uses "HA.", "BL."

    # 4. Geometry validity: count, repair, force MultiPolygon
    stats["invalid_geom_before"] = int((~gdf.geom.is_valid & gdf.geom.notna()).sum())
    gdf["geom"] = gdf.geom.apply(lambda g: make_valid(g) if g is not None and not g.is_valid else g)
    gdf["geom"] = gdf.geom.apply(_to_multipolygon)
    stats["invalid_geom_after"] = int((~gdf.geom.is_valid & gdf.geom.notna()).sum())

    # 5. Hard rules -> rejects table (kept, never silently dropped)
    reasons = pd.Series("", index=gdf.index)
    reasons[gdf[key].isna()] += "missing_key;"
    reasons[gdf.geom.isna()] += "missing_or_non_polygon_geometry;"
    dup = gdf[key].notna() & gdf.duplicated(key, keep=False)
    reasons[dup] += "duplicate_key;"
    bad_dates = gdf.start_date.notna() & gdf.end_date.notna() & (gdf.end_date < gdf.start_date)
    reasons[bad_dates] += "end_before_start;"
    is_reject = reasons != ""
    rejects = pd.DataFrame(gdf[is_reject].drop(columns="geom"))
    rejects["reject_reason"] = reasons[is_reject].str.rstrip(";")
    clean = gdf[~is_reject].copy()

    # 6. Derived fields: equal-area size in hectares, change-detection hash
    clean["calc_area_ha"] = clean.geom.to_crs(epsg=cfg["crs"]["area_epsg"]).area / 10_000
    attr_fields = [c for c in clean.columns if c not in ("geom",)]
    clean["row_hash"] = [_row_hash(r, attr_fields) for _, r in clean.iterrows()]

    stats.update(source_rows=len(raw), clean_rows=len(clean), rejected_rows=len(rejects))
    return clean, rejects, stats
