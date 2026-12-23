"""A photo never waits for the Hub camera list (a slow answer made the booth fail the photo)."""

from __future__ import annotations

import threading
import time
from typing import Any

import numpy as np

from photobooth.modules.screen.hub import HubCamera
from photobooth.modules.screen.opencv import HUB_RETRY_SECONDS, OpenCvCameras

CAMERA = HubCamera("pc:Logitech BRIO", "Logitech BRIO", 150)


class _SlowHub:
    """Answers the first list at once and every later one only after `delay` seconds."""

    def __init__(self, delay: float) -> None:
        self.delay = delay
        self.asked = 0

    def list(self) -> list[HubCamera]:
        self.asked += 1
        if self.asked > 1:
            time.sleep(self.delay)
        return [CAMERA]

    def stream_url(self, dev: str) -> str:
        return f"http://127.0.0.1:1/{dev}"


class _OpenReader:
    index = 150

    def alive(self) -> bool:
        return True

    def latest(self) -> Any:
        return np.zeros((40, 30, 3), dtype=np.uint8)


def test_a_stale_camera_list_is_renewed_in_the_background() -> None:
    hub = _SlowHub(delay=1.5)
    cameras = OpenCvCameras(hub)  # type: ignore[arg-type]
    assert cameras._hub_cameras() == {150: CAMERA}
    cameras._hub_asked_at -= HUB_RETRY_SECONDS + 1  # the list is now old
    started = time.monotonic()
    assert cameras._hub_cameras() == {150: CAMERA}
    assert time.monotonic() - started < 0.5  # answered from memory, not after the Hub's delay
    # Only one renewal runs at a time, however many pictures ask meanwhile.
    for _ in range(5):
        cameras._hub_cameras()
    deadline = time.monotonic() + 5
    while cameras._hub_asking and time.monotonic() < deadline:
        time.sleep(0.05)
    assert hub.asked == 2


def test_a_photo_from_an_open_hub_stream_needs_no_camera_list() -> None:
    hub = _SlowHub(delay=5)
    cameras = OpenCvCameras(hub)  # type: ignore[arg-type]
    cameras._readers[150] = _OpenReader()  # type: ignore[assignment]
    started = time.monotonic()
    jpeg = cameras.frame(150, None)
    assert time.monotonic() - started < 0.5
    assert jpeg[:2] == b"\xff\xd8"
    assert hub.asked == 0


def test_the_first_list_is_waited_for_by_one_asker_at_a_time() -> None:
    hub = _SlowHub(delay=0)
    cameras = OpenCvCameras(hub)  # type: ignore[arg-type]
    results: list[Any] = []
    threads = [
        threading.Thread(target=lambda: results.append(cameras._hub_cameras())) for _ in range(3)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results == [{150: CAMERA}] * 3
