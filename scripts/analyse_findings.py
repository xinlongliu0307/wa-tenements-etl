"""Test the two findings from the first real load and make the figures.

1. Corridor hypothesis: are area mismatches explained by narrow, corridor-like shapes?
2. Datum check: compare DMPE's GDA94 and GDA2020 products tenement by tenement,
   against PROJ's 7-parameter conformal transformation (GDA94 to GDA2020 (1)).

Usage:
    python scripts/analyse_findings.py [--config config.yml] [--gda94 PATH] [--gda2020 PATH]
Outputs (reports/findings/): fig1_corridor_test.png, fig2_area_agreement.png,
    fig3_datum_check.png, area_check.csv, datum_check.csv, findings.md
"""
import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import pyogrio
import yaml
from pyproj import Geod, Transformer
from sqlalchemy import create_engine, text

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RAW = "data/raw/Mining_Tenements_DMIRS_003_WA_{d}_Public_Geopackage/Mining_Tenements_DMIRS_003_WA_{d}_Public.gpkg"
OUT = Path("reports/findings")
MISC = "MISCELLANEOUS LICENCE"
BINS = [0, 50, 100, 200, 500, 1000, 2000, np.inf]
LABELS = ["<50", "50-100", "100-200", "200-500", "500-1k", "1k-2k", ">2k"]
BLUE, ORANGE, GREEN, GREY = "#0072B2", "#E69F00", "#009E73", "#999999"  # Okabe-Ito
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})


def md_table(df, floatfmt="{:.2f}"):
    cols = list(df.columns)
    fmt = lambda v: floatfmt.format(v) if isinstance(v, (float, np.floating)) else str(v)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


# --------------------------------------------------------------------------- 1. corridor test
def corridor_test(cfg, md):
    engine = create_engine(cfg["database"]["url"])
    with engine.begin() as con:
        con.execute(text(Path("sql/05_area_shape_view.sql").read_text()))
    df = pd.read_sql("SELECT * FROM tenements.v_area_check", engine)
    df["group"] = np.where(df.tenement_type == MISC, "Miscellaneous licence", "Other types")
    df["width_bin"] = pd.cut(df.eq_width_m, BINS, labels=LABELS, right=False)
    df.to_csv(OUT / "area_check.csv", index=False)

    # Survey status is controlled for by restricting to unsurveyed tenements,
    # because surveyed tenements almost never mismatch.
    uns = df[df.survey_status == "UNSURVEYED"]

    # T1: mismatch rate by width bin and group
    t1 = (uns.groupby(["width_bin", "group"], observed=False)["mismatched"]
          .agg(n="size", mismatched="sum").reset_index())
    t1["pct"] = 100 * t1.mismatched / t1.n.replace(0, np.nan)

    # T2: shape, size of the difference and its direction, by group and outcome
    t2 = (uns.groupby(["group", "mismatched"])
          .agg(n=("tenement_id", "size"), median_width_m=("eq_width_m", "median"),
               median_compactness=("compactness", "median"),
               median_abs_diff_ha=("abs_diff_ha", "median"),
               pct_calc_larger=("calc_larger", "mean")).reset_index())
    t2["pct_calc_larger"] *= 100

    # T3: indirect standardisation. If width alone explained the mismatches, miscellaneous
    # licences would mismatch at the other types' rate for each width bin.
    other_rate = (t1[t1.group == "Other types"].set_index("width_bin").pct / 100).fillna(0)
    misc_bins = t1[t1.group == "Miscellaneous licence"].set_index("width_bin")
    expected = float((misc_bins.n * other_rate).sum())
    observed = int(misc_bins.mismatched.sum())
    ratio = observed / expected if expected else np.nan

    # Figure 1: rate by width (a) and width distributions (b)
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.8))
    x = np.arange(len(LABELS))
    for off, grp, col in [(-0.2, "Miscellaneous licence", ORANGE), (0.2, "Other types", BLUE)]:
        s = t1[t1.group == grp].set_index("width_bin").reindex(LABELS)
        a.bar(x + off, s.pct.fillna(0), width=0.4, color=col, label=grp)
        for xi, (p, n) in zip(x + off, zip(s.pct.fillna(0), s.n)):
            a.annotate(f"n={int(n)}", (xi, p), xytext=(0, 2), textcoords="offset points",
                       ha="center", va="bottom", fontsize=5.5, rotation=90)
    a.set_xticks(x, LABELS)
    a.set_xlabel("Equivalent width 2A/P (m)")
    a.set_ylabel("Area mismatch > 10% (%)")
    a.set_title("(a) Mismatch rate by shape width, unsurveyed tenements", loc="left")
    a.legend(frameon=False)
    a.set_ylim(0, np.nanmax(t1.pct) * 1.2)  # headroom for the n= labels
    for grp, col in [("Miscellaneous licence", ORANGE), ("Other types", BLUE)]:
        w = np.sort(uns.loc[uns.group == grp, "eq_width_m"].dropna())
        b.step(w, np.arange(1, len(w) + 1) / len(w), color=col, label=f"{grp} (n={len(w):,})")
    b.set_xscale("log")
    b.set_xlabel("Equivalent width 2A/P (m, log scale)")
    b.set_ylabel("Cumulative fraction")
    b.set_title("(b) Shape width distribution, unsurveyed tenements", loc="left")
    b.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(OUT / "fig1_corridor_test.png", dpi=200)
    plt.close(fig)

    # Figure 2: legal vs computed area
    fig, ax = plt.subplots(figsize=(5, 4.6))
    ok = df[~df.mismatched]
    ax.scatter(ok.legal_ha, ok.calc_ha, s=4, color=GREY, alpha=0.5, lw=0, zorder=3, label=f"Within 10% (n={len(ok):,})")
    for grp, col in [("Other types", BLUE), ("Miscellaneous licence", ORANGE)]:
        s = df[df.mismatched & (df.group == grp)]
        ax.scatter(s.legal_ha, s.calc_ha, s=6, color=col, lw=0, zorder=4, label=f"Mismatch, {grp.lower()} (n={len(s)})")
    lim = [max(1e-3, df[["legal_ha", "calc_ha"]].min().min()), df[["legal_ha", "calc_ha"]].max().max()]
    ax.plot(lim, lim, color="black", lw=0.8, label="1:1")
    for f in (0.9, 1.1):
        ax.plot(lim, [v * f for v in lim], color="black", lw=0.5, ls="--")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Legal area (ha)")
    ax.set_ylabel("Computed area, GDA2020 Albers (ha)")
    ax.set_title("Legal vs computed tenement area (dashed: ±10%)", loc="left")
    ax.legend(frameon=False, fontsize=6.5, loc="upper left", markerscale=2)
    fig.tight_layout()
    fig.savefig(OUT / "fig2_area_agreement.png", dpi=200)
    plt.close(fig)

    md += ["## 1. Corridor hypothesis", "",
           f"Comparable tenements: {len(df):,}; mismatched > 10%: {int(df.mismatched.sum())}. "
           f"Unsurveyed tenements analysed: {len(uns):,}.", "",
           "**Mismatch rate by equivalent width (unsurveyed)**", "",
           md_table(t1.assign(pct=t1.pct.round(1)), "{:.1f}"), "",
           "**Shape and size of differences (unsurveyed)**", "",
           md_table(t2), "",
           f"**Width-standardised test.** Observed mismatches in miscellaneous licences: {observed}. "
           f"Expected if they mismatched at the other types' rate for the same width: {expected:.1f}. "
           f"Observed/expected ratio: {ratio:.2f} (about 1 means width explains the excess; "
           "well above 1 means something type-specific remains).", ""]
    return md


# --------------------------------------------------------------------------- 2. datum check
def load_points(path):
    g = pyogrio.read_dataframe(path, columns=["tenid"])
    tid = g.tenid.str.strip().str.upper().str.replace(r"\s+", " ", regex=True)
    # Bounding-box centre as the reference point: robust (even for invalid shapes) and it
    # moves by exactly the datum shift, so it is a fair point to compare between products.
    b = g.geometry.bounds
    return pd.DataFrame({"tid": tid, "lon": (b.minx + b.maxx) / 2, "lat": (b.miny + b.maxy) / 2,
                         "xmax": b.maxx})


def datum_test(gda94, gda2020, md):
    m = load_points(gda94).merge(load_points(gda2020), on="tid", suffixes=("_94", "_20"))
    geod = Geod(ellps="GRS80")
    az, _, dist = geod.inv(m.lon_94.values, m.lat_94.values, m.lon_20.values, m.lat_20.values)
    m["shift_m"], m["shift_az_deg"] = dist, np.mod(az, 360)
    t = Transformer.from_crs(4283, 7844, always_xy=True)
    lon_p, lat_p = t.transform(m.lon_94.values, m.lat_94.values)
    try:  # PROJ chooses the operation at transform time; report the one it used
        ref = t.get_last_used_operation().description
    except Exception:
        ref = t.description
    _, _, res = geod.inv(lon_p, lat_p, m.lon_20.values, m.lat_20.values)
    m["resid_vs_conformal_cm"] = res * 100
    to_m = lambda x, lat: (x - 129.0) * 111320 * np.cos(np.radians(lat))
    m["east_of_129_m_94"] = to_m(m.xmax_94, m.lat_94)
    m["east_of_129_m_20"] = to_m(m.xmax_20, m.lat_20)
    m.to_csv(OUT / "datum_check.csv", index=False)

    offshore = m.lon_94 < 110
    border = m[m.xmax_20 > 129.0].copy()
    border["class"] = np.where(border.xmax_94 <= 129.0 + 1e-7, "On or inside 129E in GDA94",
                               "Already east of 129E in GDA94")

    # Figure 3
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(13, 4))
    a.hist(m.shift_m, bins=60, color=BLUE)
    a.set_xlabel("Shift GDA94 to GDA2020 (m)")
    a.set_ylabel("Tenements")
    a.set_title(f"(a) Datum shift per tenement (n={len(m):,})", loc="left")
    main = m[~offshore]
    sc = b.scatter(main.lon_94, main.lat_94, c=main.resid_vs_conformal_cm, s=1, cmap="viridis", lw=0)
    fig.colorbar(sc, ax=b, label="DMPE GDA2020 minus conformal-only (cm)")
    b.set_aspect(1 / np.cos(np.radians(-25)))
    b.set_xlabel("Longitude")
    b.set_ylabel("Latitude")
    b.set_title("(b) Distortion component (mainland)", loc="left")
    for cls, col in [("On or inside 129E in GDA94", GREEN), ("Already east of 129E in GDA94", ORANGE)]:
        s = border[border["class"] == cls]
        c.scatter(s.east_of_129_m_20, s.lat_20, s=12, color=col, label=f"{cls} (n={len(s)})")
    c.set_xscale("symlog", linthresh=1)
    c.set_xlabel("Extent east of 129°E in GDA2020 (m, symlog)")
    c.set_ylabel("Latitude")
    c.set_title("(c) Tenements crossing 129°E", loc="left")
    c.legend(frameon=False, fontsize=6.5)
    fig.tight_layout()
    fig.savefig(OUT / "fig3_datum_check.png", dpi=200)
    plt.close(fig)

    q = lambda s, p: np.nanpercentile(s, p)
    summary = pd.DataFrame({
        "group": ["Mainland", "Offshore (lon < 110)"],
        "n": [int((~offshore).sum()), int(offshore.sum())],
        "median_shift_m": [np.median(m.shift_m[~offshore]), np.median(m.shift_m[offshore]) if offshore.any() else np.nan],
        "median_azimuth_deg": [np.median(m.shift_az_deg[~offshore]), np.median(m.shift_az_deg[offshore]) if offshore.any() else np.nan],
        "median_resid_cm": [np.median(m.resid_vs_conformal_cm[~offshore]), np.median(m.resid_vs_conformal_cm[offshore]) if offshore.any() else np.nan],
        "p95_resid_cm": [q(m.resid_vs_conformal_cm[~offshore], 95), q(m.resid_vs_conformal_cm[offshore], 95) if offshore.any() else np.nan],
    })
    btab = (border.groupby("class")
            .agg(n=("tid", "size"), median_east_m_94=("east_of_129_m_94", "median"),
                 median_east_m_20=("east_of_129_m_20", "median"),
                 max_east_m_20=("east_of_129_m_20", "max")).reset_index())
    beyond = border[border["class"] == "Already east of 129E in GDA94"].sort_values("east_of_129_m_20", ascending=False)

    md += ["## 2. Datum check (GDA94 vs GDA2020 products)", "",
           f"Matched tenements: {len(m):,}. Reference transformation: {ref}.", "",
           md_table(summary), "",
           "**Tenements extending east of 129°E in GDA2020**", "",
           md_table(btab, "{:.1f}"), "",
           "**Already east of 129°E in the GDA94 source**", "",
           md_table(beyond[["tid", "lat_20", "east_of_129_m_94", "east_of_129_m_20"]].round(2), "{:.2f}"), ""]
    return md


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="config.yml")
    p.add_argument("--gda94", default=RAW.format(d="GDA94"))
    p.add_argument("--gda2020", default=RAW.format(d="GDA2020"))
    args = p.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    md = ["# Findings from the DMIRS-003 load", ""]
    md = corridor_test(cfg, md)
    md = datum_test(args.gda94, args.gda2020, md)
    (OUT / "findings.md").write_text("\n".join(md) + "\n")
    print((OUT / "findings.md").read_text())


if __name__ == "__main__":
    main()
