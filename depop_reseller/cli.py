"""Command-line interface: scan, export deals, version."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from depop_reseller import __version__
from depop_reseller.config.logging_config import setup_logging
from depop_reseller.config.settings import default_brand_multipliers_path, load_settings
from depop_reseller.orchestration.service import ScanService
from depop_reseller.processing.export_csv import write_deals_csv, write_deals_csv_path


def _read_keywords_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def _cmd_version(_: argparse.Namespace) -> int:
    print(__version__)
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    settings = load_settings(args.config)
    settings.scraper.headless = args.headless
    if args.max_pages is not None:
        settings.scraper.max_pages_per_keyword = args.max_pages
    if args.concurrent is not None:
        settings.scraper.max_concurrent_keywords = args.concurrent
    if args.data_dir:
        settings.paths.data_dir = Path(args.data_dir)
    setup_logging(settings.paths.log_dir, settings.log_level)

    keywords: list[str] = []
    keywords.extend(args.keyword)
    for fp in args.keywords_file:
        keywords.extend(_read_keywords_file(Path(fp)))
    keywords = [k for k in keywords if k]
    if not keywords:
        print("error: provide -k/--keyword and/or --keywords-file", file=sys.stderr)
        return 2

    svc = ScanService(settings)

    def on_kw(kw: str, rows: int, err: str | None) -> None:
        line = f"{kw}\t{rows} rows"
        if err:
            line += f"\tERROR: {err}"
        print(line, flush=True)

    svc.run_scan_blocking(keywords, expand_typos=args.expand_typos, on_keyword_done=on_kw)
    print("Scan finished.", flush=True)
    return 0


def _cmd_export_deals(args: argparse.Namespace) -> int:
    settings = load_settings(args.config)
    if args.data_dir:
        settings.paths.data_dir = Path(args.data_dir)
    keywords: list[str] = []
    keywords.extend(args.keyword)
    for fp in args.keywords_file:
        keywords.extend(_read_keywords_file(Path(fp)))
    keywords = [k for k in keywords if k]
    if not keywords:
        print("error: provide -k/--keyword and/or --keywords-file", file=sys.stderr)
        return 2

    brand = Path(args.brand_json) if args.brand_json else None
    if brand and not brand.is_file():
        print(f"error: brand file not found: {brand}", file=sys.stderr)
        return 2
    bpath = brand if brand and brand.is_file() else default_brand_multipliers_path()

    svc = ScanService(settings)
    deals = svc.deals_for_keywords(keywords, bpath)
    out = Path(args.output) if args.output else None
    if out:
        write_deals_csv_path(deals, out)
        print(f"Wrote {len(deals)} rows to {out}", file=sys.stderr)
    else:
        write_deals_csv(deals, sys.stdout)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="depop-reseller-cli",
        description="Depop Reseller — headless scan and CSV export",
    )
    sub = p.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="Run Playwright keyword scrape into SQLite")
    p_scan.add_argument("-k", "--keyword", action="append", default=[], help="Search keyword (repeatable)")
    p_scan.add_argument(
        "--keywords-file",
        action="append",
        default=[],
        metavar="PATH",
        help="File with one keyword per line (repeatable)",
    )
    p_scan.add_argument("--config", type=Path, default=None, help="config.toml / config.yaml path")
    p_scan.add_argument("--data-dir", type=Path, default=None, help="Override SQLite data directory")
    p_scan.add_argument("--headless", action=argparse.BooleanOptionalAction, default=True)
    p_scan.add_argument("--expand-typos", action="store_true", help="Include typo variant searches")
    p_scan.add_argument("--max-pages", type=int, default=None, help="Max scroll rounds per keyword")
    p_scan.add_argument("--concurrent", type=int, default=None, metavar="N", help="Concurrent keywords")
    p_scan.set_defaults(func=_cmd_scan)

    p_exp = sub.add_parser("export-deals", help="Export scored deals from DB as CSV")
    p_exp.add_argument("-k", "--keyword", action="append", default=[], help="Keyword (repeatable)")
    p_exp.add_argument(
        "--keywords-file",
        action="append",
        default=[],
        metavar="PATH",
        help="File with one keyword per line (repeatable)",
    )
    p_exp.add_argument("--config", type=Path, default=None, help="config.toml / config.yaml path")
    p_exp.add_argument("--data-dir", type=Path, default=None, help="Override SQLite data directory")
    p_exp.add_argument("-o", "--output", type=Path, default=None, help="Output file (default: stdout)")
    p_exp.add_argument(
        "--brand-json",
        type=Path,
        default=None,
        help="brand_multipliers.json path (default: packaged default)",
    )
    p_exp.set_defaults(func=_cmd_export_deals)

    p_ver = sub.add_parser("version", help="Print version and exit")
    p_ver.set_defaults(func=_cmd_version)

    return p


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
