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
gdf = gpd.read_postgis(sql, engine, geom_col="geom")

# Mainland map; offshore features (e.g. Christmas Island) are counted, not drawn
offshore = gdf.geom.bounds.maxx < 110
main = gdf[~offshore].to_crs(epsg=cfg["crs"]["area_epsg"])

# Six most common types get their own colour; the rest are grouped as Other
top = list(main.tenement_type.value_counts().index[:6])
main["map_class"] = main.tenement_type.where(main.tenement_type.isin(top), "OTHER")
order = top + (["OTHER"] if (main.map_class == "OTHER").any() else [])

# Colour-vision-accessible palette (Okabe-Ito), grey for Other
palette = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#999999"]
fig, ax = plt.subplots(figsize=(9, 8))
for colour, cls in zip(palette, order):
    part = main[main.map_class == cls]
    part.plot(ax=ax, color=colour, edgecolor="none", label=f"{cls.title()} ({len(part):,})")
ax.set_title("Current mining tenements in Western Australia (DMIRS-003)")
ax.set_axis_off()
ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=7, frameon=False,
          title="Tenement type (count)", title_fontsize=7)
ax.annotate(f"Projection: GDA2020 Australian Albers (EPSG:9473). {int(offshore.sum())} offshore "
            "features (e.g. Christmas Island) not shown.\nSource: Mining Tenements (DMIRS-003), "
            "State of Western Australia (DMPE).", xy=(0.01, 0.01), xycoords="figure fraction",
            fontsize=6, color="grey")
out = Path("reports/tenements_map.png")
fig.savefig(out, dpi=200, bbox_inches="tight")
print(f"Wrote {out} ({len(main)} mainland features, {int(offshore.sum())} offshore)")
