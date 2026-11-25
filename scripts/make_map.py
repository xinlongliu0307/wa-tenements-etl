"""Read current tenements back from PostGIS and export a map (round-trip check + cartography)."""
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import yaml
from sqlalchemy import create_engine

cfg = yaml.safe_load(Path(sys.argv[1] if len(sys.argv) > 1 else "config.yml").read_text())
engine = create_engine(cfg["database"]["url"])
sql = (f"SELECT tenement_id, tenement_type, geom FROM {cfg['database']['schema']}."
       f"{cfg['database']['core_table']} WHERE is_current")
gdf = gpd.read_postgis(sql, engine, geom_col="geom").to_crs(epsg=cfg["crs"]["area_epsg"])

# Colour-vision-accessible palette (Okabe-Ito)
palette = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#F0E442"]
fig, ax = plt.subplots(figsize=(9, 8))
for colour, (ttype, part) in zip(palette, gdf.groupby("tenement_type")):
    part.plot(ax=ax, color=colour, edgecolor="black", linewidth=0.2, label=f"{ttype} ({len(part)})")
ax.set_title("Current mining tenements loaded to PostGIS")
ax.set_axis_off()
ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=7, frameon=False, title="Tenement type (count)", title_fontsize=7)
ax.annotate("Projection: GDA2020 Australian Albers (EPSG:9473)", xy=(0.01, 0.01),
            xycoords="figure fraction", fontsize=6, color="grey")
out = Path("reports/tenements_map.png")
fig.savefig(out, dpi=200, bbox_inches="tight")
print(f"Wrote {out} ({len(gdf)} features)")
