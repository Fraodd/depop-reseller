"""Cross-platform desktop notifications (Windows via plyer)."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def notify_deal(title: str, message: str, app_name: str = "Depop Reseller") -> None:
    try:
        from plyer import notification

        notification.notify(
            title=title[:64],
            message=message[:256],
            app_name=app_name,
            timeout=6,
        )
    except Exception as e:
        logger.debug("Desktop notification unavailable: %s", e)
