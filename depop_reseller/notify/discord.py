"""Optional Discord webhook alerts."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

_USER_AGENT = "DepopReseller/1.0 (Discord webhook)"


def post_deal_webhook(webhook_url: str, content: str) -> tuple[bool, str]:
    """
    POST JSON {content} to a Discord webhook.
    Returns (success, error_message). error_message is empty on success.
    """
    url = webhook_url.strip()
    if not url:
        return False, "Webhook URL is empty."
    payload = json.dumps({"content": content[:1900]}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": _USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            ok = 200 <= resp.status < 300
            if not ok:
                return False, f"HTTP {resp.status}"
            return True, ""
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", errors="replace")[:300]
        except OSError:
            body = ""
        msg = f"HTTP {e.code}: {body or e.reason}"
        logger.warning("Discord webhook failed: %s", msg)
        return False, msg
    except urllib.error.URLError as e:
        msg = str(e.reason) if e.reason else str(e)
        logger.warning("Discord webhook failed: %s", msg)
        return False, msg


def test_discord_webhook(webhook_url: str) -> tuple[bool, str]:
    """Send a short test message (for the GUI Test button)."""
    return post_deal_webhook(
        webhook_url,
        "**Depop Reseller** — webhook test. You can delete this message.",
    )
