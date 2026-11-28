"""Test whether small miscellaneous licences have legal areas recorded at set values (e.g. 1 ha).

Hypothesis: for very small titles the legal area is recorded at a minimum or rounded value
(such as 1 ha or 0.1 ha) rather than the mapped area. If true we expect:
  T1 heaping:   far more legal areas at exactly 1.0 (and 0.1) ha than at neighbouring values
  T2 floor:     tenements recorded at 1.0 ha mostly map SMALLER than 1 ha (floor), not
                spread evenly either side (rounding to the nearest hectare)
  T3 type:      the spike is specific to miscellaneous licences
  T4 excess:    removing heaped values brings the width-standardised ratio (1.59) close to 1

Reads reports/findings/area_check.csv written by scripts/analyse_findings.py.
Writes reports/findings/fig4_legal_area_heaping.png and appends to reports/findings/findings.md.
"""
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path("reports/findings")
BINS = [0, 50, 100, 200, 500, 1000, 2000, np.inf]
HEAPED = [0.1, 1.0]
NEIGHBOURS = [0.05, 0.08, 0.09, 0.1, 0.11, 0.12, 0.15, 0.2, 0.5, 0.8, 0.9, 1.0, 1.1, 1.2, 1.5, 2.0]
ORANGE, BLUE, GREY = "#E69F00", "#0072B2", "#999999"
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})


def md_table(df):
    fmt = lambda v: f"{v:.2f}" if isinstance(v, (float, np.floating)) else str(v)
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    return "\n".join(lines + ["| " + " | ".join(fmt(v) for v in r) + " |" for r in df.itertuples(index=False)])


def oe_ratio(uns):
    """Observed/expected mismatches for miscellaneous licences, standardised by width bin."""
    uns = uns.assign(wbin=pd.cut(uns.eq_width_m, BINS, right=False))
    g = uns.groupby(["wbin", "is_misc"], observed=False)["mismatched"].agg(["size", "sum"]).unstack()
    other_rate = (g[("sum", False)] / g[("size", False)].replace(0, np.nan)).fillna(0)
    expected = float((g[("size", True)] * other_rate).sum())
    observed = int(g[("sum", True)].sum())
    return observed, expected, observed / expected if expected else np.nan


def main():
    df = pd.read_csv(OUT / "area_check.csv")
    df["mismatched"] = df.mismatched.astype(str).str.lower() == "true"
    df["is_misc"] = df.tenement_type == "MISCELLANEOUS LICENCE"
    df["legal_r"] = df.legal_ha.round(4)
    df["heaped"] = df.legal_r.isin(HEAPED)
    md = ["", "## 3. Legal-area recording test (miscellaneous licences)", ""]

    # T1 + T3: how many tenements sit at each exact legal value, by group
    t1 = (df[df.legal_r.isin(NEIGHBOURS)]
          .groupby(["legal_r", "is_misc"]).size().unstack(fill_value=0)
          .reindex(NEIGHBOURS, fill_value=0)
          .rename(columns={True: "misc_licences", False: "other_types"}).reset_index()
          .rename(columns={"legal_r": "legal_area_ha"}))
    for col in ["misc_licences", "other_types"]:
        if col not in t1:
            t1[col] = 0
    md += ["**T1/T3. Count of tenements at exact legal-area values**", "", md_table(t1[["legal_area_ha", "misc_licences", "other_types"]]), ""]

    # T2: for misc licences recorded at 1.0 and 0.1 ha, how does the mapped area compare?
    rows = []
    for v in HEAPED:
        s = df[df.is_misc & (df.legal_r == v)]
        if len(s):
            rows.append({"legal_area_ha": v, "n": len(s),
                         "pct_mapped_smaller": 100 * (s.calc_ha < v).mean(),
                         "pct_mapped_within_10pct": 100 * (s.rel_diff.abs() <= 0.10).mean(),
                         "median_mapped_ha": s.calc_ha.median(),
                         "p10_mapped_ha": s.calc_ha.quantile(0.10),
                         "p90_mapped_ha": s.calc_ha.quantile(0.90),
                         "n_mismatched": int(s.mismatched.sum())})
    t2 = pd.DataFrame(rows)
    md += ["**T2. Mapped area of miscellaneous licences recorded at heaped values**", "",
           md_table(t2) if len(t2) else "No miscellaneous licences at these values.", ""]

    # T4: does the type-specific excess disappear without the heaped values?
    uns = df[df.survey_status == "UNSURVEYED"]
    o_all, e_all, r_all = oe_ratio(uns)
    o_ex, e_ex, r_ex = oe_ratio(uns[~uns.heaped])
    heaped_mis = int((uns.is_misc & uns.heaped & uns.mismatched).sum())
    md += ["**T4. Width-standardised ratio with and without heaped legal values (unsurveyed)**", "",
           md_table(pd.DataFrame({
               "dataset": ["All", f"Excluding legal area in {HEAPED} ha"],
               "observed": [o_all, o_ex], "expected": [round(e_all, 1), round(e_ex, 1)],
               "ratio": [r_all, r_ex]})), "",
           f"Miscellaneous-licence mismatches at a heaped legal value: {heaped_mis} of {o_all}.", ""]

    # Figure 4
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.6))
    small = df[df.legal_ha.between(0.01, 20)]
    bins = np.logspace(-2, np.log10(20), 131)
    a.hist(small.loc[small.is_misc, "legal_ha"], bins=bins, color=ORANGE, label="Miscellaneous licence")
    a.hist(small.loc[~small.is_misc, "legal_ha"], bins=bins, color=BLUE, alpha=0.7, label="Other types")
    a.set_xscale("log")
    a.set_yscale("log")
    a.set_xlabel("Recorded legal area (ha, log scale)")
    a.set_ylabel("Tenements")
    a.set_title("(a) Recorded legal areas up to 20 ha (log counts)", loc="left")
    a.legend(frameon=False)
    s = df[df.is_misc & (df.legal_r == 1.0)]
    if len(s):
        b.hist(s.calc_ha.clip(lower=1e-3), bins=np.logspace(-3, 1, 61), color=ORANGE)
        b.axvline(1.0, color="black", lw=0.8)
        b.axvspan(0.9, 1.1, color=GREY, alpha=0.3, lw=0)
    b.set_xscale("log")
    b.set_xlabel("Mapped area (ha, log scale)")
    b.set_ylabel("Tenements")
    b.set_title(f"(b) Mapped area of misc. licences recorded at 1.0 ha (n={len(s)})", loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "fig4_legal_area_heaping.png", dpi=200)
    plt.close(fig)

    text = "\n".join(md) + "\n"
    report = OUT / "findings.md"
    old = report.read_text() if report.exists() else ""
    marker = "\n## 3. Legal-area recording test"
    report.write_text(old.split(marker)[0].rstrip("\n") + "\n" + text)  # replace section if rerun
    print(text)


if __name__ == "__main__":
    main()
