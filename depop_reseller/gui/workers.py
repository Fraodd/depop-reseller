"""Background scan thread."""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

from depop_reseller.config.settings import AppSettings

logger = logging.getLogger(__name__)
from depop_reseller.notify.desktop import notify_deal
from depop_reseller.notify.discord import post_deal_webhook
from depop_reseller.orchestration.service import ScanService
from depop_reseller.storage.cache import DebounceCache


class ScanWorker(QObject):
    finished = Signal()
    failed = Signal(str)
    keyword_done = Signal(str, int, object)
    deals_updated = Signal(list)

    def __init__(
        self,
        service: ScanService,
        keywords: list[str],
        expand_typos: bool,
        brand_path: Path | None,
    ) -> None:
        super().__init__()
        self._service = service
        self._keywords = keywords
        self._expand_typos = expand_typos
        self._brand_path = brand_path
        self._debounce = DebounceCache(ttl_sec=service.settings.deal.discord_debounce_hours * 3600)

    def run(self) -> None:
        try:
            def on_kw(kw: str, rows: int, err: str | None) -> None:
                self.keyword_done.emit(kw, rows, err)

            self._service.run_scan_blocking(
                self._keywords,
                expand_typos=self._expand_typos,
                on_keyword_done=on_kw,
            )
            deals = self._service.deals_for_keywords(self._keywords, self._brand_path)
            self._maybe_alert(deals, self._service.settings)
            self.deals_updated.emit(deals)
        except Exception as e:
            self.failed.emit(str(e))
        finally:
            self.finished.emit()

    def _maybe_alert(self, deals: list[dict], settings: AppSettings) -> None:
        threshold = settings.deal.alert_min_score
        webhook = settings.discord_webhook_url
        for d in deals:
            if d.get("score", 0) < threshold:
                continue
            lid = str(d.get("listing_id", ""))
            if not self._debounce.allow(lid):
                continue
            title = d.get("title", "Deal")[:80]
            msg = (
                f"Score {d.get('score', 0):.0f} | "
                f"Price {_cents(d.get('price_cents'))} → "
                f"Est {_cents(d.get('estimated_cents'))} | "
                f"{d.get('url', '')}"
            )
            notify_deal("Depop deal alert", msg)
            if webhook:
                ok, err = post_deal_webhook(webhook, f"**{title}**\n{msg}")
                if not ok:
                    logger.warning("Discord alert failed: %s", err)


def _cents(v: object) -> str:
    try:
        n = float(v) / 100.0
        return f"${n:,.2f}"
    except (TypeError, ValueError):
        return "—"


def start_scan_thread(
    service: ScanService,
    keywords: list[str],
    expand_typos: bool,
    brand_path: Path | None,
    *,
    on_finished: Callable[[], None] | None = None,
) -> tuple[QThread, ScanWorker]:
    thread = QThread()
    worker = ScanWorker(service, keywords, expand_typos, brand_path)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.finished.connect(thread.quit)
    worker.finished.connect(worker.deleteLater)
    thread.finished.connect(thread.deleteLater)
    if on_finished:
        thread.finished.connect(on_finished)
    return thread, worker
