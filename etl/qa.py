"""QA: data-quality checks on the clean data and a Markdown report."""
from datetime import datetime

from .transform import UNIT_TO_HA


def run_checks(clean, rejects, tstats, cfg):
    q = cfg["qa"]
    checks = []

    def add(name, value, passed, note=""):
        checks.append({"check": name, "value": value, "pass": bool(passed), "note": note})

    add("Rows extracted", tstats["source_rows"], tstats["source_rows"] > 0)
    add("Rows rejected (see rejects table)", tstats["rejected_rows"], True,
        ", ".join(sorted(set(";".join(rejects["reject_reason"]).split(";")))) if len(rejects) else "")
    add("Source CRS", tstats["source_crs"], True, f"stored as {tstats['storage_crs']}")
    add("Invalid geometries before repair", tstats["invalid_geom_before"], True, "repaired with make_valid")
    add("Invalid geometries after repair", tstats["invalid_geom_after"], tstats["invalid_geom_after"] == 0)

    xmin, ymin, xmax, ymax = q["wa_bbox"]
    b = clean.geom.bounds
    outside = int(((b.minx < xmin) | (b.maxx > xmax) | (b.miny < ymin) | (b.maxy > ymax)).sum())
    add("Features outside WA extent", outside, outside == 0)

    for col, allowed in q.get("allowed_values", {}).items():
        bad = int((~clean[col].isin(allowed) & clean[col].notna()).sum())
        add(f"Unexpected values in {col}", bad, bad == 0, f"allowed: {allowed}")

    for col in cfg["columns"]:
        n = int(clean[col].isna().sum())
        if n:
            add(f"Nulls in {col}", n, True, "informational")

    factor = clean["area_unit"].map(UNIT_TO_HA)
    comparable = factor.notna() & clean["legal_area"].notna() & (clean["legal_area"] > 0)
    rel = (clean.loc[comparable, "calc_area_ha"]
           - clean.loc[comparable, "legal_area"] * factor[comparable]).abs() \
        / (clean.loc[comparable, "legal_area"] * factor[comparable])
    mismatched = int((rel > q["area_tolerance"]).sum())
    add(f"Computed vs legal area differs > {q['area_tolerance']:.0%}", mismatched, True,
        f"{int(comparable.sum())} comparable features; flag for review, not rejected")
    return checks


def write_report(checks, load_stats, path, source):
    lines = [
        "# QA report",
        "",
        f"- Run: {datetime.now():%Y-%m-%d %H:%M}",
        f"- Source: `{source}`",
        "",
        "| Check | Value | Result | Note |",
        "|---|---|---|---|",
    ]
    for c in checks:
        lines.append(f"| {c['check']} | {c['value']} | {'PASS' if c['pass'] else 'FAIL'} | {c['note']} |")
    if load_stats:
        lines += ["", "## Load summary", "", "| Inserted | Updated | Retired | Unchanged |",
                  "|---|---|---|---|",
                  f"| {load_stats['inserted']} | {load_stats['updated']} | "
                  f"{load_stats['retired']} | {load_stats['unchanged']} |"]
        if "post_load" in load_stats:
            lines += ["", "## Post-load checks (in PostGIS)", ""]
            lines += [f"- {k}: {v}" for k, v in load_stats["post_load"].items()]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
