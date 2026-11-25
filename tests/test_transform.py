import geopandas as gpd
import pytest
import yaml
from shapely.geometry import Polygon, box

from etl.qa import run_checks
from etl.transform import transform

CFG = yaml.safe_load(open("config.yml"))


def _frame(rows):
    return gpd.GeoDataFrame(rows, crs=7844)


def _row(tenid, geom=None, start="2020-01-01", end="2025-01-01"):
    return {"tenid": tenid, "type": "MINING LEASE", "survstatus": "SURVEYED",
            "tenstatus": "LIVE", "holder1": "A Pty Ltd", "grantdate": start,
            "startdate": start, "enddate": end, "legal_area": 100.0, "unit_of_me": "HA",
            "geometry": geom if geom is not None else box(120, -25, 120.01, -24.99)}


def test_invalid_geometry_is_repaired():
    bowtie = Polygon([(120, -25), (120.1, -25.1), (120.1, -25), (120, -25.1)])
    clean, rejects, stats = transform(_frame([_row("M 1/1", bowtie)]), CFG)
    assert stats["invalid_geom_before"] == 1
    assert stats["invalid_geom_after"] == 0
    assert clean.geom.iloc[0].geom_type == "MultiPolygon"


def test_hard_rule_failures_go_to_rejects():
    rows = [_row(None), _row("M 1/2"), _row("M 1/2"), _row("M 1/3", start="2021-01-01", end="2020-01-01")]
    clean, rejects, _ = transform(_frame(rows), CFG)
    assert len(clean) == 0
    assert set(";".join(rejects.reject_reason).split(";")) == {
        "missing_key", "duplicate_key", "end_before_start"}


def test_key_is_normalised_and_hash_is_stable():
    a, _, _ = transform(_frame([_row("  m 1/4 ")]), CFG)
    b, _, _ = transform(_frame([_row("M 1/4")]), CFG)
    assert a.tenement_id.iloc[0] == "M 1/4"
    assert a.row_hash.iloc[0] == b.row_hash.iloc[0]


def test_missing_source_field_raises():
    with pytest.raises(KeyError):
        transform(_frame([_row("M 1/5")]).drop(columns="tenstatus"), CFG)


def test_qa_flags_features_outside_wa():
    clean, rejects, stats = transform(_frame([_row("M 1/6", box(150, -30, 150.1, -29.9))]), CFG)
    checks = {c["check"]: c for c in run_checks(clean, rejects, stats, CFG)}
    assert checks["Features outside WA extent"]["value"] == 1
    assert not checks["Features outside WA extent"]["pass"]


def test_area_unit_trailing_full_stop_is_removed():
    row = _row("M 1/7")
    row["unit_of_me"] = "HA."
    clean, _, _ = transform(_frame([row]), CFG)
    assert clean.area_unit.iloc[0] == "HA"
