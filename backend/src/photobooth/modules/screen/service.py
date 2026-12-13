"""TV screen services: the PC camera the TV booth photographs with, and TV pairing codes."""

from __future__ import annotations

import hmac
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from photobooth.core.kiosk_pairing import DeviceCredentialRegistry
from photobooth.modules.screen.domain import (
    HUB_CAMERA_INDEX_BASE,
    TV_CODE_DIGITS,
    TV_CODE_MAX_TRIES,
    TV_CODE_TTL_SECONDS,
    CameraChoiceStore,
    PcCameraInfo,
    PcCameras,
)

Clock = Callable[[], float]
CAPTURE_WIDTHS = (1920, 2048, 2560, 3840)
DEFAULT_CAPTURE_WIDTH = CAPTURE_WIDTHS[-1]


class PcCameraService:
    """The camera an organizer chose in Admin for the TV booth."""

    def __init__(
        self,
        cameras: PcCameras,
        choice: CameraChoiceStore,
        default_camera: Callable[[], int | None] = lambda: None,
        resolution: CameraChoiceStore | None = None,
    ) -> None:
        self._cameras = cameras
        self._choice = choice
        self._default_camera = default_camera
        self._resolution = resolution
        self._resolution_lock = threading.Lock()

    def cameras(self) -> list[PcCameraInfo]:
        return self._cameras.available()

    def chosen(self) -> int | None:
        return self._choice.load()

    def _active_camera(self) -> int | None:
        index = self.chosen()
        return index if index is not None else self._default_camera()

    def chosen_is_hub(self) -> bool:
        """True when the chosen camera is one the Mice Hub shares (the PC must not open it)."""
        index = self._active_camera()
        return index is not None and index >= HUB_CAMERA_INDEX_BASE

    def choose(self, index: int | None) -> None:
        self._choice.save(index)

    def capture_width(self) -> int:
        width = self._resolution.load() if self._resolution is not None else None
        return width if width in CAPTURE_WIDTHS else DEFAULT_CAPTURE_WIDTH

    def set_capture_width(self, width: int) -> None:
        if self._resolution is not None:
            with self._resolution_lock:
                self._resolution.save(width)

    def frame(self, max_width: int | None = None) -> bytes:
        index = self._active_camera()
        if index is None:
            index = 0  # until an organizer chooses: the PC's first camera, like a browser does
        width = self.capture_width()
        return self._cameras.frame(index, min(max_width, width) if max_width else width)

    def preview(self, index: int, max_width: int | None = None) -> bytes:
        return self._cameras.frame(index, max_width)

    def close(self) -> None:
        self._cameras.close()


@dataclass(frozen=True)
class _PendingTvCode:
    code: str
    expires_at: float
    tries_left: int


class TvPairingService:
    """Short codes an organizer reads off Admin and types on the TV, once.

    Six digits are easy to type with a TV remote. A code lives two minutes, a new one replaces the
    old one, and five wrong tries end it, so guessing is not a way in.
    """

    def __init__(
        self, credentials: DeviceCredentialRegistry, clock: Clock = time.monotonic
    ) -> None:
        self._credentials = credentials
        self._clock = clock
        self._pending: _PendingTvCode | None = None
        self._lock = threading.Lock()

    def new_code(self) -> tuple[str, int]:
        code = str(secrets.randbelow(10**TV_CODE_DIGITS)).zfill(TV_CODE_DIGITS)
        with self._lock:
            self._pending = _PendingTvCode(
                code, self._clock() + TV_CODE_TTL_SECONDS, TV_CODE_MAX_TRIES
            )
        return code, int(TV_CODE_TTL_SECONDS)

    def open_guest_screen(self) -> tuple[str, str]:
        return self._credentials.issue(screen=True)

    def consume(self, code: str | None, *, screen: bool = False) -> tuple[str, str] | None:
        """New (cookie_token, device_key) when `code` is the current code, else None."""
        typed = (code or "").strip()
        with self._lock:
            pending = self._pending
            if pending is None:
                return None
            if self._clock() > pending.expires_at:
                self._pending = None
                return None
            if not hmac.compare_digest(typed.encode(), pending.code.encode()):
                left = pending.tries_left - 1
                self._pending = (
                    None if left <= 0 else _PendingTvCode(pending.code, pending.expires_at, left)
                )
                return None
            self._pending = None
        return self._credentials.issue(screen=screen)
