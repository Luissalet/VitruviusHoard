"""Render and import open starting points into a Vitruvius Design data directory."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vitruvius_hoard.browser import BrowserWorker
from vitruvius_hoard.hoard_link.atomic import write_json_atomic
from vitruvius_hoard.template_catalog.catalog import catalog_dir
from vitruvius_hoard.template_catalog.ingest import ingested, render_originals, source_ids
from vitruvius_hoard.template_catalog.render import QUALITY_MINIMUM


def main():
    parser = argparse.ArgumentParser(description="Importar plantillas abiertas y renderizar miniaturas.")
    parser.add_argument("--data-dir", type=Path, required=True, help="Carpeta de datos del módulo Diseño.")
    parser.add_argument("--cache", type=Path, help="Carpeta de descargas verificadas. Por defecto, en los datos.")
    parser.add_argument("--source", action="append", choices=source_ids())
    parser.add_argument("--minimum", type=int, default=QUALITY_MINIMUM, choices=range(0, 101), metavar="0–100")
    parser.add_argument("--maximum-per-source", type=int)
    parser.add_argument("--originals-only", action="store_true")
    parser.add_argument("--skip-originals", action="store_true")
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.minimum <= 10:
        parser.error("--minimum debe estar entre 0 y 10")
    root = catalog_dir(args.data_dir)
    root.mkdir(parents=True, exist_ok=True)
    cache = args.cache or root / "downloads"
    browser = BrowserWorker(root, timeout_s=30)
    report = []

    def record(row):
        report.append(row)
        print(json.dumps(row, ensure_ascii=True), flush=True)

    try:
        if not args.skip_originals:
            report.extend(render_originals(root, browser))
        if not args.originals_only:
            ingested(root, browser, cache, args.source or source_ids(), minimum=args.minimum,
                     maximum=args.maximum_per_source, rebuild=args.rebuild, progress=record)
    finally:
        browser.stop()
        write_json_atomic(root / "import-report.json", report)
    counts = Counter(row["status"] for row in report)
    print(json.dumps(counts, ensure_ascii=True))
    return int(bool(counts["source_failed"]))


if __name__ == "__main__":
    sys.exit(main())
