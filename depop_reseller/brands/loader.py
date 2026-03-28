"""Load brand multipliers from JSON."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class BrandInfo:
    multiplier: float
    tier: str


def load_brand_map(path: Path) -> dict[str, BrandInfo]:
    if not path.is_file():
        return {}
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, BrandInfo] = {}
    for name, meta in data.items():
        if name.startswith("_"):
            continue
        if isinstance(meta, dict):
            m = float(meta.get("multiplier", 1.0))
            t = str(meta.get("tier", "unknown"))
            out[name.strip().lower()] = BrandInfo(m, t)
    return out


def lookup_brand(brands: dict[str, BrandInfo], raw: str | None) -> BrandInfo:
    if not raw:
        return BrandInfo(1.0, "unknown")
    key = raw.strip().lower()
    return brands.get(key, BrandInfo(1.0, "unknown"))
