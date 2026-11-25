"""Run the full pipeline:  python -m etl.run [--config config.yml] [--source FILE] [--dry-run]"""
import argparse
import logging
from datetime import datetime, timezone
from pathlib import Path

import yaml

from .extract import extract
from .load import ensure_schema, get_engine, load, log_run
from .qa import run_checks, write_report
from .transform import transform

log = logging.getLogger("etl")


def main(argv=None):
    p = argparse.ArgumentParser(description="WA mining tenements ETL into PostGIS")
    p.add_argument("--config", default="config.yml")
    p.add_argument("--source", help="override source.path in config")
    p.add_argument("--dry-run", action="store_true", help="extract, transform and QA only")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    cfg = yaml.safe_load(Path(args.config).read_text())
    source = args.source or cfg["source"]["path"]
    started = datetime.now(timezone.utc)

    raw, layer = extract(source, cfg["source"].get("layer"))
    log.info("Extracted %d rows from %s (layer %s)", len(raw), source, layer)

    clean, rejects, tstats = transform(raw, cfg)
    log.info("Transformed: %d clean, %d rejected", len(clean), len(rejects))

    checks = run_checks(clean, rejects, tstats, cfg)
    failed = [c["check"] for c in checks if not c["pass"]]

    lstats = None
    if failed:
        log.error("QA failed, load skipped: %s", failed)
    elif not args.dry_run:
        engine = get_engine(cfg)
        ensure_schema(engine)
        lstats = load(clean, rejects, cfg, engine)
        log_run(engine, cfg, started, source, tstats, lstats)
        log.info("Loaded: %s", {k: v for k, v in lstats.items() if k != "post_load"})

    write_report(checks, lstats, Path("reports/qa_report.md"), source)
    archive = Path("reports/archive") / f"qa_report_{started:%Y%m%d_%H%M}.md"
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_text(Path("reports/qa_report.md").read_text())
    log.info("QA report written to reports/qa_report.md")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
