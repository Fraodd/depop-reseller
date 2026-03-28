"""Application settings: defaults, env overrides, optional TOML/YAML file."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore[no-redef]

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore[assignment]


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_brand_multipliers_path() -> Path:
    """Package-local brand JSON; stable regardless of process CWD."""
    return Path(__file__).resolve().parents[1] / "brands" / "brand_multipliers.json"


@dataclass
class RateLimitConfig:
    min_delay_sec: float = 2.0
    max_delay_sec: float = 5.0
    min_interval_between_searches_sec: float = 3.0
    token_bucket_capacity: int = 10
    token_refill_per_sec: float = 0.3


@dataclass
class ScraperConfig:
    headless: bool = True
    max_pages_per_keyword: int = 5
    page_timeout_ms: int = 45000
    navigation_timeout_ms: int = 60000
    max_concurrent_keywords: int = 1
    human_like_scroll: bool = False
    retry_max_attempts: int = 3
    retry_base_delay_sec: float = 1.5


@dataclass
class ValuationConfig:
    iqr_multiplier: float = 1.5
    percentile_low: float = 5.0
    percentile_high: float = 95.0
    use_percentile_fallback: bool = True
    min_sample_size: int = 5
    likes_log_scale: float = 0.05
    likes_cap_multiplier: float = 1.25


@dataclass
class DealConfig:
    score_weights: dict[str, float] = field(
        default_factory=lambda: {
            "underprice": 0.45,
            "demand": 0.2,
            "freshness": 0.15,
            "brand": 0.2,
        }
    )
    alert_min_score: float = 75.0
    highlight_min_score: float = 60.0
    hype_keywords: tuple[str, ...] = (
        "vintage",
        "rare",
        "deadstock",
        "y2k",
        "archive",
        "collab",
        "limited",
    )
    discord_debounce_hours: float = 6.0


@dataclass
class FeeConfig:
    platform_fee_rate: float = 0.10
    payment_processing_rate: float = 0.034
    payment_processing_fixed_cents: int = 30
    estimated_shipping_out_cents: int = 600
    estimated_shipping_in_cents: int = 600


@dataclass
class PathsConfig:
    data_dir: Path = field(default_factory=lambda: _project_root() / "data")
    log_dir: Path = field(default_factory=lambda: _project_root() / "logs")
    brand_multipliers_path: Path = field(default_factory=default_brand_multipliers_path)


@dataclass
class AppSettings:
    rate_limit: RateLimitConfig = field(default_factory=RateLimitConfig)
    scraper: ScraperConfig = field(default_factory=ScraperConfig)
    valuation: ValuationConfig = field(default_factory=ValuationConfig)
    deal: DealConfig = field(default_factory=DealConfig)
    fees: FeeConfig = field(default_factory=FeeConfig)
    paths: PathsConfig = field(default_factory=PathsConfig)
    database_filename: str = "depop_reseller.db"
    discord_webhook_url: str = ""
    log_level: str = "INFO"
    config_file: Path | None = None

    @property
    def database_path(self) -> Path:
        self.paths.data_dir.mkdir(parents=True, exist_ok=True)
        return self.paths.data_dir / self.database_filename


def _deep_update_dataclass(obj: Any, data: dict[str, Any]) -> None:
    for key, value in data.items():
        if not hasattr(obj, key):
            continue
        current = getattr(obj, key)
        if hasattr(current, "__dataclass_fields__") and isinstance(value, dict):
            _deep_update_dataclass(current, value)
        elif isinstance(current, Path) and isinstance(value, str):
            setattr(obj, key, Path(value))
        elif isinstance(current, tuple) and isinstance(value, list):
            setattr(obj, key, tuple(value))
        else:
            setattr(obj, key, value)


def load_settings(config_path: Path | str | None = None) -> AppSettings:
    settings = AppSettings()
    path: Path | None = None
    if config_path:
        path = Path(config_path)
    elif os.environ.get("DEPOP_RESELLER_CONFIG"):
        path = Path(os.environ["DEPOP_RESELLER_CONFIG"])
    else:
        for candidate in (_project_root() / "config.toml", _project_root() / "config.yaml"):
            if candidate.is_file():
                path = candidate
                break

    if path and path.is_file():
        raw = path.read_bytes()
        if path.suffix.lower() in (".yaml", ".yml"):
            if yaml is None:
                raise ImportError("PyYAML required for YAML config: pip install pyyaml")
            data = yaml.safe_load(raw.decode("utf-8")) or {}
        else:
            data = tomllib.loads(raw.decode("utf-8"))
        _deep_update_dataclass(settings, data)
        settings.config_file = path

    if os.environ.get("DEPOP_RESELLER_DISCORD_WEBHOOK"):
        settings.discord_webhook_url = os.environ["DEPOP_RESELLER_DISCORD_WEBHOOK"].strip()
    if os.environ.get("DEPOP_RESELLER_LOG_LEVEL"):
        settings.log_level = os.environ["DEPOP_RESELLER_LOG_LEVEL"].strip()

    settings.paths.data_dir.mkdir(parents=True, exist_ok=True)
    settings.paths.log_dir.mkdir(parents=True, exist_ok=True)
    return settings
