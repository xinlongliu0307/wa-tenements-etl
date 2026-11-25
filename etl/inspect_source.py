"""Profile a source file before mapping it:  python -m etl.inspect_source data/raw/<file>"""
import sys

import geopandas as gpd

from .extract import list_layers


def main(path):
    for layer in list_layers(path):
        gdf = gpd.read_file(path, layer=layer, engine="pyogrio")
        print(f"\nLayer: {layer}   rows: {len(gdf)}   CRS: {gdf.crs}")
        print(f"Geometry types: {gdf.geom_type.value_counts().to_dict()}")
        print(f"Bounds: {gdf.total_bounds.round(3).tolist()}")
        print("\nField                     dtype       nulls  example")
        for col in gdf.columns.drop(gdf.geometry.name):
            ex = gdf[col].dropna().iloc[0] if gdf[col].notna().any() else ""
            print(f"{col:<25} {str(gdf[col].dtype):<11} {gdf[col].isna().sum():>5}  {str(ex)[:40]}")


if __name__ == "__main__":
    main(sys.argv[1])
