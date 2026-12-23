"""Infrastructure: this PC's cameras through OpenCV, and the file that remembers the choice.

A camera is opened when a picture of it is first asked for and kept open by a reader thread
while pictures keep being asked for; after a quiet spell it is closed again, so the camera light
goes out and the PC's own browser can use the camera.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import cv2

from photobooth.modules.screen.domain import (
    HUB_CAMERA_INDEX_BASE,
    CameraUnavailableError,
    PcCameraInfo,
)
from photobooth.modules.screen.hub import HubCamera, HubCameras

log = logging.getLogger("photobooth.screen")

# The camera's own best mode: 4K webcams give 4K (and most others full HD) at 30 fps only as
# MJPG (the raw mode they fall back to is smaller or slower). A camera that can not give 4K
# gives the nearest size it has. The browser camera asks for the same.
CAPTURE_WIDTH = 3840
CAPTURE_HEIGHT = 2160
JPEG_QUALITY = 92
PROBE_LIMIT = 6
IDLE_SECONDS = 120.0  # guests pause longer than 20 s between pictures; reopening is slow
RELEASE_SECONDS = 1.0  # how long to wait for a stopped reader to let go of its camera
FIRST_FRAME_SECONDS = 10.0  # a camera (or the Hub stream) can take several seconds to start
STALE_SECONDS = 2.0
LIST_CACHE_SECONDS = 30.0
HUB_RETRY_SECONDS = 5.0  # a Hub that is off is not asked again for every picture


# Windows lists video capture devices in the order OpenCV numbers them; asked through PowerShell
# (WinRT), so no extra package is needed. Anything that goes wrong just leaves "Camera N".
_NAMES_SCRIPT = (
    "Add-Type -AssemblyName System.Runtime.WindowsRuntime;"
    "$null=[Windows.Devices.Enumeration.DeviceInformation,Windows.Devices.Enumeration,"
    "ContentType=WindowsRuntime];"
    "$m=([System.WindowsRuntimeSystemExtensions].GetMethods()|Where-Object{$_.Name -eq 'AsTask'"
    " -and $_.GetParameters().Count -eq 1 -and"
    " $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0];"
    "$op=[Windows.Devices.Enumeration.DeviceInformation]::FindAllAsync("
    "[Windows.Devices.Enumeration.DeviceClass]::VideoCapture);"
    "$t=$m.MakeGenericMethod([Windows.Devices.Enumeration.DeviceInformationCollection])"
    ".Invoke($null,@($op));$t.Wait();"
    "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
    "$t.Result|ForEach-Object{$_.Name}"
)


def camera_names() -> list[str]:
    """This PC's camera names, in OpenCV's index order (empty when Windows will not say)."""
    if sys.platform != "win32":
        return []
    try:
        done = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _NAMES_SCRIPT],
            capture_output=True,
            timeout=15,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if done.returncode != 0:
        return []
    text = done.stdout.decode("utf-8", errors="replace").lstrip("﻿")
    return [line.strip() for line in text.splitlines() if line.strip()]


class _Reader:
    """One open camera, read continuously on its own thread."""

    def __init__(self, index: int, source: str | None = None) -> None:
        self.index = index
        self._source = source  # a Hub stream address; None means this PC's camera `index`
        self._lock = threading.Lock()
        self._latest: Any = None
        self._latest_at = 0.0
        self._last_used = time.monotonic()
        self._ready = threading.Event()
        self._stop = threading.Event()
        self.failed = False
        self._thread = threading.Thread(target=self._run, name=f"pc-camera-{index}", daemon=True)
        self._thread.start()

    def alive(self) -> bool:
        return self._thread.is_alive() and not self.failed

    def stop(self) -> None:
        self._stop.set()

    def join(self, timeout: float) -> None:
        """Wait for the camera to be released (the thread releases it as it ends)."""
        self._thread.join(timeout)

    def touch(self) -> None:
        with self._lock:
            self._last_used = time.monotonic()

    def _run(self) -> None:
        if self._source is not None:
            # The Hub already holds the webcam and shares it as MJPEG; no mode to ask for.
            capture = cv2.VideoCapture(self._source, cv2.CAP_FFMPEG)
        else:
            capture = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
            if not capture.isOpened():
                capture.release()
                capture = cv2.VideoCapture(self.index)
        try:
            if not capture.isOpened():
                self.failed = True
                return
            if self._source is None:
                capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc(*"MJPG"))
                capture.set(cv2.CAP_PROP_FRAME_WIDTH, CAPTURE_WIDTH)
                capture.set(cv2.CAP_PROP_FRAME_HEIGHT, CAPTURE_HEIGHT)
            misses = 0
            while not self._stop.is_set():
                ok, image = capture.read()
                now = time.monotonic()
                if ok and image is not None:
                    misses = 0
                    with self._lock:
                        self._latest = image
                        self._latest_at = now
                    self._ready.set()
                else:
                    misses += 1
                    if misses > 50:
                        self.failed = True
                        return
                    time.sleep(0.05)
                with self._lock:
                    idle = now - self._last_used > IDLE_SECONDS
                if idle:
                    return
        except Exception:  # an unplugged camera must never take the booth down
            log.exception("camera %s stopped", self.index)
            self.failed = True
        finally:
            capture.release()
            self._ready.set()

    def latest(self) -> Any:
        self.touch()
        self._ready.wait(FIRST_FRAME_SECONDS)
        with self._lock:
            if self._latest is None or time.monotonic() - self._latest_at > STALE_SECONDS:
                return None
            return self._latest


class OpenCvCameras:
    def __init__(self, hub: HubCameras | None = None) -> None:
        self._hub = hub  # None: no Hub, only this PC's own cameras
        self._hub_known: dict[int, HubCamera] = {}
        self._hub_asked_at: float | None = None
        self._hub_asking = False
        self._readers: dict[int, _Reader] = {}
        self._lock = threading.Lock()
        self._listed: list[PcCameraInfo] = []
        self._listed_at: float | None = None

    def _reader(self, index: int, source: str | None = None) -> _Reader:
        with self._lock:
            reader = self._readers.get(index)
            if reader is not None and reader.alive() and reader._source == source:
                return reader
        if reader is not None:
            # Another source now sits behind this index (or the reader died): let go first.
            reader.stop()
            reader.join(RELEASE_SECONDS)
        with self._lock:
            current = self._readers.get(index)
            if current is None or current is reader:
                current = _Reader(index, source)
                self._readers[index] = current
            return current

    def _ask_hub(self) -> dict[int, HubCamera]:
        """Ask the Hub for its cameras (can take seconds) and remember an answer that has some."""
        assert self._hub is not None
        listed = self._hub.list()
        with self._lock:
            # An empty answer (Hub busy, slow or just restarting) must not wipe a list that worked:
            # keep the last good one, and ask again soon.
            if listed or not self._hub_known:
                self._hub_known = {camera.index: camera for camera in listed}
            self._hub_asked_at = time.monotonic()
            self._hub_asking = False
            return self._hub_known

    def _refresh_hub_list(self) -> None:
        try:
            self._ask_hub()
        except Exception:  # a failed refresh must never leave "asking" set, or it is never retried
            log.exception("Hub camera list refresh failed")
            with self._lock:
                self._hub_asking = False
                self._hub_asked_at = time.monotonic()

    def _hub_cameras(self) -> dict[int, HubCamera]:
        """The Hub's cameras. Once a list is known it is returned at once, whoever asks.

        The Hub can take ~10 s to answer (it asks ffmpeg for webcams), so a stale list is renewed
        in the background: a photo (or a preview picture) never waits for it. Only the very first
        list has nothing to fall back on and is waited for.
        """
        if self._hub is None:
            return {}
        with self._lock:
            asked_at = self._hub_asked_at
            fresh = asked_at is not None and time.monotonic() - asked_at < HUB_RETRY_SECONDS
            if fresh or self._hub_asking:
                if self._hub_known or asked_at is not None:
                    return self._hub_known
            elif self._hub_known:
                self._hub_asking = True
                threading.Thread(
                    target=self._refresh_hub_list, name="hub-camera-list", daemon=True
                ).start()
                return self._hub_known
            self._hub_asking = True
        return self._ask_hub()

    def default_hub_camera(self) -> int | None:
        cameras = self._hub_cameras()
        usb = next(
            (index for index, camera in cameras.items() if camera.dev.startswith("pc:")), None
        )
        return usb if usb is not None else next(iter(cameras), None)

    def available(self) -> list[PcCameraInfo]:
        now = time.monotonic()
        with self._lock:
            if self._listed_at is not None and now - self._listed_at < LIST_CACHE_SECONDS:
                return list(self._listed)
            open_now = {i for i, r in self._readers.items() if r.alive()}
        names = camera_names()
        found: list[PcCameraInfo] = []
        for index in range(PROBE_LIMIT):
            if index not in open_now:
                capture = cv2.VideoCapture(index)
                try:
                    if not capture.isOpened():
                        continue
                finally:
                    capture.release()
            name = names[index] if index < len(names) else f"Camera {index + 1}"
            found.append(PcCameraInfo(index=index, label=f"{index + 1}. {name}"))
        if self._hub is not None:
            shared = self._hub.list()
            found.extend(PcCameraInfo(index=c.index, label=f"Hub: {c.name}") for c in shared)
            with self._lock:
                self._hub_known = {c.index: c for c in shared}
                self._hub_asked_at = time.monotonic()
        with self._lock:
            self._listed = found
            self._listed_at = time.monotonic()
        return list(found)

    def frame(self, index: int, max_width: int | None) -> bytes:
        if index >= HUB_CAMERA_INDEX_BASE:
            with self._lock:
                open_reader = self._readers.get(index)
                if open_reader is not None and not open_reader.alive():
                    open_reader = None
            if open_reader is not None:
                # The stream is already open: a photo needs no list from the Hub.
                image = open_reader.latest()
            else:
                shared = self._hub_cameras().get(index)
                if shared is None or self._hub is None:
                    raise CameraUnavailableError(f"no Hub camera {index}")
                source = self._hub.stream_url(shared.dev)
                image = self._reader(index, source).latest()
                if image is None:  # the stream was still starting: one more try with a fresh reader
                    image = self._reader(index, source).latest()
        elif index < 0 or index >= PROBE_LIMIT:
            raise CameraUnavailableError(f"no camera {index}")
        else:
            image = self._reader(index).latest()
            if image is None:  # the camera was still waking up: one more try with a fresh reader
                image = self._reader(index).latest()
        if image is None:
            raise CameraUnavailableError(f"camera {index} gives no picture")
        height, width = image.shape[:2]
        longest = max(width, height)
        if max_width is not None and longest > max_width:
            scale = max_width / longest
            image = cv2.resize(
                image, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA
            )
        ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
        if not ok:
            raise CameraUnavailableError("the picture could not be encoded")
        return bytes(encoded.tobytes())

    def close(self) -> None:
        with self._lock:
            readers = list(self._readers.values())
            self._readers.clear()
        for reader in readers:
            reader.stop()
        deadline = time.monotonic() + RELEASE_SECONDS
        for reader in readers:
            reader.join(max(0.0, deadline - time.monotonic()))


class JsonCameraChoiceStore:
    """The chosen camera index, in `<instance>\\config\\pc-camera.json`."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> int | None:
        try:
            value = json.loads(self._path.read_text(encoding="utf-8")).get("index")
        except (OSError, ValueError, AttributeError):
            return None
        return value if isinstance(value, int) and not isinstance(value, bool) else None

    def save(self, index: int | None) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"index": index}), encoding="utf-8")
        os.replace(tmp, self._path)
