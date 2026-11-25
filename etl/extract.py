"""Extract: read a spatial snapshot (GeoPackage, File Geodatabase or Shapefile)."""
from pathlib import Path

import geopandas as gpd
import pyogrio


def list_layers(path):
    return [name for name, _ in pyogrio.list_layers(path)]


def extract(path, layer=None):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Source not found: {path}")
    layer = layer or list_layers(path)[0]
    gdf = gpd.read_file(path, layer=layer, engine="pyogrio")
    gdf.columns = [c.lower() if c != gdf.geometry.name else c for c in gdf.columns]
    return gdf, layer
