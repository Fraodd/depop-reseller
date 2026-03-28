"""Serialize deal rows (list of dicts) to CSV for GUI and CLI."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import TextIO

# Stable column order for spreadsheets
DEAL_FIELDNAMES = [
    "listing_id",
    "title",
    "url",
    "price_cents",
    "estimated_cents",
    "profit_cents",
    "roi_percent",
    "score",
    "confidence",
    "likes",
    "brand",
]


def write_deals_csv(deals: list[dict], fp: TextIO) -> None:
    writer = csv.DictWriter(fp, fieldnames=DEAL_FIELDNAMES, extrasaction="ignore")
    writer.writeheader()
    for row in deals:
        out = {k: row.get(k, "") for k in DEAL_FIELDNAMES}
        writer.writerow(out)


def deals_to_csv_string(deals: list[dict]) -> str:
    buf = io.StringIO()
    write_deals_csv(deals, buf)
    return buf.getvalue()


def write_deals_csv_path(deals: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        write_deals_csv(deals, f)
