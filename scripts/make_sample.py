"""Generate two SYNTHETIC tenement snapshots for testing (not real DMPE data).

snapshot_1.gpkg : 200 tenements with deliberate defects
snapshot_2.gpkg : a later snapshot (status changes, new and removed tenements)
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
from shapely.geometry import Polygon, box

rng = np.random.default_rng(42)
OUT = Path("data/raw")
OUT.mkdir(parents=True, exist_ok=True)
TYPES = ["E", "M", "P", "L", "G"]


def make_rows(n, start_id=1):
    rows = []
    for i in range(start_id, start_id + n):
        lon, lat = rng.uniform(115, 128), rng.uniform(-33, -18)
        w, h = rng.uniform(0.01, 0.2, size=2)
        t = rng.choice(TYPES)
        start = np.datetime64("2010-01-01") + np.timedelta64(int(rng.integers(0, 4000)), "D")
        rows.append({
            "tenid": f"{t} {i:02d}/{rng.integers(100, 9999):05d}",
            "type": {"E": "EXPLORATION LICENCE", "M": "MINING LEASE", "P": "PROSPECTING LICENCE",
                     "L": "MISCELLANEOUS LICENCE", "G": "GENERAL PURPOSE LEASE"}[t],
            "survstatus": rng.choice(["SURVEYED", "UNSURVEYED"]),
            "tenstatus": rng.choice(["LIVE", "PENDING"], p=[0.8, 0.2]),
            "holder1": f"Example Resources Pty Ltd {rng.integers(1, 40)}",
            "grantdate": str(start),
            "startdate": str(start),
            "enddate": str(start + np.timedelta64(365 * 5, "D")),
            "unit_of_me": "HA",
            "geometry": box(lon, lat, lon + w, lat + h),
        })
    gdf = gpd.GeoDataFrame(rows, crs=7844)
    gdf["legal_area"] = (gdf.to_crs(9473).area / 10_000).round(2)
    return gdf


s1 = make_rows(200)
# deliberate defects
s1.loc[0, "geometry"] = Polygon([(120, -25), (120.1, -25.1), (120.1, -25), (120, -25.1)])  # bow-tie
s1.loc[1, "tenid"] = None                                     # missing key
s1.loc[2, "tenid"] = s1.loc[3, "tenid"]                       # duplicate key
s1.loc[4, ["startdate", "enddate"]] = ["2020-01-01", "2019-01-01"]  # end before start
s1.loc[5, "legal_area"] = s1.loc[5, "legal_area"] * 3         # area mismatch (flag only)
s1.loc[6, "tenid"] = "  " + s1.loc[6, "tenid"].lower() + " "  # messy key text
s1.loc[7, "holder1"] = "   "                                  # blank attribute
s1.to_file(OUT / "snapshot_1.gpkg", driver="GPKG")

s2 = s1.drop(index=[1, 2, 3, 4]).copy()          # carry over the clean records
s2 = s2.drop(index=s2.index[-10:])               # 10 tenements removed (expired)
s2.loc[s2.index[10:25], "tenstatus"] = "LIVE"    # status changes
s2.loc[s2.index[10:25], "holder1"] = "Transferred Holdings Ltd"
s2 = gpd.GeoDataFrame(
    np.concatenate([s2.values, make_rows(12, start_id=500).values]),  # 12 new tenements
    columns=s2.columns, crs=7844)
s2.to_file(OUT / "snapshot_2.gpkg", driver="GPKG")
print("Wrote", OUT / "snapshot_1.gpkg", "and", OUT / "snapshot_2.gpkg")
