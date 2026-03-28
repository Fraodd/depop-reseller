"""Thread-friendly façade for GUI: run scan in background, query deals."""

from __future__ import annotations

import asyncio
import sqlite3
import threading
from collections.abc import Callable
from pathlib import Path

from depop_reseller.config.settings import AppSettings, load_settings
from depop_reseller.orchestration.scanner import build_deal_rows_for_keyword, scan_all_keywords
from depop_reseller.storage.database import connect, ensure_schema


class ScanService:
    """Owns DB connection and cancellation for one app instance."""

    def __init__(self, settings: AppSettings | None = None) -> None:
        self.settings = settings or load_settings()
        self._conn = connect(self.settings.database_path)
        ensure_schema(self._conn)
        self._thread_cancel = threading.Event()

    @property
    def conn(self) -> sqlite3.Connection:
        return self._conn

    def reload_settings(self, settings: AppSettings) -> None:
        self.settings = settings

    def cancel(self) -> None:
        self._thread_cancel.set()

    def reset_cancel(self) -> None:
        self._thread_cancel.clear()

    def run_scan_blocking(
        self,
        keywords: list[str],
        *,
        expand_typos: bool = False,
        on_keyword_done: Callable[[str, int, str | None], None] | None = None,
    ) -> None:
        self.reset_cancel()
        loop = asyncio.new_event_loop()
        try:
            asyncio.set_event_loop(loop)
            cancel_event = asyncio.Event()

            async def watch_cancel() -> None:
                while not self._thread_cancel.is_set():
                    await asyncio.sleep(0.15)
                cancel_event.set()

            async def runner() -> None:
                watcher = asyncio.create_task(watch_cancel())
                try:
                    await scan_all_keywords(
                        self._conn,
                        self.settings,
                        keywords,
                        expand_typos=expand_typos,
                        cancel_event=cancel_event,
                        on_keyword_done=on_keyword_done,
                    )
                finally:
                    watcher.cancel()
                    try:
                        await watcher
                    except asyncio.CancelledError:
                        pass

            loop.run_until_complete(runner())
        finally:
            loop.close()

    def deals_for_keyword(self, keyword: str, brand_path: Path | None = None) -> list[dict]:
        path = brand_path or self.settings.paths.brand_multipliers_path
        return build_deal_rows_for_keyword(self._conn, self.settings, keyword, path)

    def deals_for_keywords(self, keywords: list[str], brand_path: Path | None = None) -> list[dict]:
        path = brand_path or self.settings.paths.brand_multipliers_path
        by_id: dict[str, dict] = {}
        for kw in keywords:
            for row in build_deal_rows_for_keyword(self._conn, self.settings, kw, path):
                cur = by_id.get(row["listing_id"])
                if cur is None or row["score"] > cur["score"]:
                    by_id[row["listing_id"]] = row
        return sorted(by_id.values(), key=lambda x: x["score"], reverse=True)
