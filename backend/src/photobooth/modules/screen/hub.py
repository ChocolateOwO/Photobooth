"""Infrastructure: cameras the Mice Hub shares, so the booth and the Hub never fight over a webcam.

Opt-in. `PHOTOBOOTH_HUB_URL` in the instance env file (for example `http://127.0.0.1:8642`) turns
it on; unset or invalid means no Hub and nothing else in the booth changes. The Hub shares every
camera it holds as MJPEG at `GET /api/dev/cam.stream?dev=<dev>` and lists them at
`GET /api/cameras`.

This is deliberately not a general URL fetcher (the same rules as Reconize's hub_link):

* only plain http on this PC's loopback, with an explicit port, and nothing after the port;
* no user name or password in the address;
* only the two fixed Hub paths are ever requested; redirects are never followed;
* the camera list is read with a time limit and a size limit, and each row must look like a Hub id.
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.request
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlsplit

from photobooth.modules.screen.domain import HUB_CAMERA_INDEX_BASE

log = logging.getLogger("photobooth.screen")

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
LIST_TIMEOUT_SECONDS = 12.0  # the Hub's first list can take ~10 s while it asks ffmpeg for webcams
MAX_LIST_BYTES = 256 * 1024
MAX_CAMERAS = 32
# The Hub's camera ids: "pc:<webcam name>", "cam:<id>", "wifi:<address>".
DEV_RE = re.compile(r"^(pc|cam|wifi):[^\x00-\x1f\x7f]{1,120}$")

# Hub cameras live above the PC's own indices (0-5) in the one number the booth remembers.
HUB_INDEX_BASE = HUB_CAMERA_INDEX_BASE
HUB_INDEX_SPAN = 800  # numbers 100..899


@dataclass(frozen=True)
class HubCamera:
    dev: str
    name: str
    index: int


def parse_hub_url(raw: str | None) -> str | None:
    """The trusted base address (`http://127.0.0.1:8642`), or None for "no Hub". Never raises."""
    value = (raw or "").strip()
    if not value:
        return None
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        return None
    host = (parts.hostname or "").lower()
    if (
        parts.scheme != "http"
        or parts.username
        or parts.password
        or host not in LOOPBACK_HOSTS
        or not port
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
    ):
        return None
    shown = f"[{host}]" if ":" in host else host
    return f"http://{shown}:{port}"


def valid_dev(dev: str | None) -> bool:
    return bool(dev) and DEV_RE.match(dev or "") is not None


def stable_indexes(devs: list[str]) -> dict[str, int]:
    """One fixed number per Hub camera, so the organizer's choice survives list changes.

    The number comes from the camera's id; a clash (rare) is settled in sorted order.
    """
    taken: set[int] = set()
    out: dict[str, int] = {}
    for dev in sorted(devs):
        number = HUB_INDEX_BASE + zlib.crc32(dev.encode("utf-8")) % HUB_INDEX_SPAN
        while number in taken:
            number = HUB_INDEX_BASE + (number - HUB_INDEX_BASE + 1) % HUB_INDEX_SPAN
        taken.add(number)
        out[dev] = number
    return out


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


Opener = Callable[..., Any]


def _default_opener(request: urllib.request.Request, timeout: float) -> Any:
    return urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout)


class HubCameras:
    """The Hub's camera list (cached by the caller) and the address of one camera's stream."""

    def __init__(self, base_url: str, opener: Opener = _default_opener) -> None:
        self._base = base_url
        self._opener = opener

    def stream_url(self, dev: str) -> str:
        if not valid_dev(dev):
            raise ValueError("not a Hub camera id")
        return f"{self._base}/api/dev/cam.stream?dev={quote(dev, safe='')}"

    def list(self) -> list[HubCamera]:
        """The Hub's cameras; empty when the Hub is off, slow or answers anything odd."""
        started = time.monotonic()
        try:
            request = urllib.request.Request(  # noqa: S310 - fixed loopback base, fixed path
                f"{self._base}/api/cameras", headers={"Accept": "application/json"}
            )
            with self._opener(request, LIST_TIMEOUT_SECONDS) as response:
                if getattr(response, "status", 200) != 200:
                    return []
                body = response.read(MAX_LIST_BYTES + 1)
            if len(body) > MAX_LIST_BYTES:
                return []
            data = json.loads(body.decode("utf-8"))
        except (OSError, ValueError, urllib.error.URLError):
            log.info("Hub camera list not available (%.1fs)", time.monotonic() - started)
            return []
        rows = data.get("cameras") if isinstance(data, dict) else None
        rows = rows if isinstance(rows, list) else []
        names: dict[str, str] = {}
        for row in rows[:MAX_CAMERAS]:
            if not isinstance(row, dict):
                continue
            dev = str(row.get("dev") or "")
            if valid_dev(dev) and dev not in names:
                names[dev] = str(row.get("name") or dev)[:120]
        numbers = stable_indexes(list(names))
        return [HubCamera(dev, name, numbers[dev]) for dev, name in names.items()]
