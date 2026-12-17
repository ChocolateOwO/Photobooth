"""Hub cameras for the booth: the safe client and the OpenCV reader, with a fake Hub."""

from __future__ import annotations

import json
import time
import urllib.request
from typing import Any, ClassVar

import numpy as np
import pytest

from photobooth.modules.screen import opencv as opencv_module
from photobooth.modules.screen.domain import HUB_CAMERA_INDEX_BASE, CameraUnavailableError
from photobooth.modules.screen.hub import HubCameras, parse_hub_url, stable_indexes, valid_dev
from photobooth.modules.screen.opencv import OpenCvCameras

BASE = "http://127.0.0.1:8642"


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200) -> None:
        self._body = body
        self.status = status

    def read(self, limit: int = -1) -> bytes:
        return self._body if limit < 0 else self._body[:limit]

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_: object) -> None:
        return None


def fake_hub(rows: Any, seen: list[str] | None = None, status: int = 200) -> Any:
    def opener(request: urllib.request.Request, timeout: float) -> FakeResponse:
        if seen is not None:
            seen.append(request.full_url)
        assert timeout <= 15
        return FakeResponse(json.dumps(rows).encode(), status)

    return opener


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        "   ",
        "https://127.0.0.1:8642",
        "http://127.0.0.1",
        "http://192.168.1.5:8642",
        "http://example.com:8642",
        "http://user:pw@127.0.0.1:8642",
        "http://127.0.0.1:8642/api",
        "http://127.0.0.1:8642/?x=1",
        "http://127.0.0.1:8642/#frag",
        "http://127.0.0.1:notaport",
    ],
)
def test_only_a_plain_loopback_address_with_a_port_is_a_hub(raw: str | None) -> None:
    assert parse_hub_url(raw) is None


@pytest.mark.parametrize(
    ("raw", "base"),
    [
        ("http://127.0.0.1:8642", BASE),
        ("http://127.0.0.1:8642/", BASE),
        ("http://localhost:9000", "http://localhost:9000"),
        ("http://[::1]:8642", "http://[::1]:8642"),
    ],
)
def test_a_loopback_hub_address_is_accepted(raw: str, base: str) -> None:
    assert parse_hub_url(raw) == base


def test_dev_ids_must_look_like_the_hubs() -> None:
    assert valid_dev("pc:Integrated Camera")
    assert valid_dev("cam:7")
    assert valid_dev("wifi:192.168.1.40")
    assert not valid_dev("")
    assert not valid_dev(None)
    assert not valid_dev("file:C:/secret")
    assert not valid_dev("pc:")
    assert not valid_dev("pc:bad\nname")


def test_the_list_keeps_only_valid_rows_and_numbers_them_stably() -> None:
    rows = {
        "ok": True,
        "cameras": [
            {"dev": "pc:Webcam", "name": "Webcam", "kind": "pc", "live": True},
            {"dev": "cam:2", "name": "Door", "kind": "cam", "live": False},
            {"dev": "file:/etc/passwd", "name": "bad"},
            {"dev": "pc:Webcam", "name": "again"},
            "junk",
        ],
    }
    seen: list[str] = []
    hub = HubCameras(BASE, fake_hub(rows, seen))
    first = hub.list()
    assert seen == [f"{BASE}/api/cameras"]
    assert [(c.dev, c.name) for c in first] == [("pc:Webcam", "Webcam"), ("cam:2", "Door")]
    assert all(c.index >= HUB_CAMERA_INDEX_BASE for c in first)
    # The same camera keeps its number when another one joins the list.
    rows["cameras"].append({"dev": "wifi:10.0.0.9", "name": "Wifi"})
    second = {c.dev: c.index for c in HubCameras(BASE, fake_hub(rows)).list()}
    assert second["pc:Webcam"] == first[0].index
    assert len(set(second.values())) == 3


def test_numbers_never_clash() -> None:
    devs = [f"cam:{n}" for n in range(300)]
    numbers = stable_indexes(devs)
    assert len(set(numbers.values())) == 300
    assert all(HUB_CAMERA_INDEX_BASE <= n < 900 for n in numbers.values())


@pytest.mark.parametrize("answer", [{"cameras": "nope"}, [], {"ok": False}, 5])
def test_an_odd_answer_is_an_empty_list(answer: Any) -> None:
    assert HubCameras(BASE, fake_hub(answer)).list() == []


def test_a_hub_that_is_off_or_slow_is_an_empty_list() -> None:
    def refused(request: urllib.request.Request, timeout: float) -> Any:
        raise ConnectionRefusedError

    assert HubCameras(BASE, refused).list() == []
    assert HubCameras(BASE, fake_hub({"cameras": []}, status=503)).list() == []


def test_a_huge_answer_is_dropped() -> None:
    def opener(request: urllib.request.Request, timeout: float) -> FakeResponse:
        return FakeResponse(b" " * (300 * 1024))

    assert HubCameras(BASE, opener).list() == []


def test_the_stream_address_is_fixed_and_the_id_is_escaped() -> None:
    hub = HubCameras(BASE)
    assert hub.stream_url("pc:Integrated Camera") == (
        f"{BASE}/api/dev/cam.stream?dev=pc%3AIntegrated%20Camera"
    )
    assert hub.stream_url("pc:x&dev=file").count("dev=") == 1  # "&" and "=" are escaped
    with pytest.raises(ValueError):
        hub.stream_url("http://evil/x")


class FakeCapture:
    opened: ClassVar[list[Any]] = []

    def __init__(self, source: Any, backend: int | None = None) -> None:
        self.source = source
        self.backend = backend
        FakeCapture.opened.append((source, backend))

    def isOpened(self) -> bool:  # noqa: N802 - cv2's name
        return not (isinstance(self.source, int) and self.source >= 0)

    def set(self, *_: object) -> bool:
        return True

    def read(self) -> tuple[bool, Any]:
        return True, np.zeros((20, 40, 3), dtype=np.uint8)

    def release(self) -> None:
        return None


@pytest.fixture
def fake_cv2(monkeypatch: pytest.MonkeyPatch) -> type[FakeCapture]:
    FakeCapture.opened = []
    monkeypatch.setattr(opencv_module.cv2, "VideoCapture", FakeCapture)
    monkeypatch.setattr(opencv_module, "camera_names", lambda: [])
    return FakeCapture


def test_without_a_hub_nothing_changes(fake_cv2: type[FakeCapture]) -> None:
    cameras = OpenCvCameras()
    assert cameras.available() == []
    with pytest.raises(CameraUnavailableError):
        cameras.frame(HUB_CAMERA_INDEX_BASE + 3, None)
    assert all(not isinstance(s, str) for s, _ in fake_cv2.opened)


def test_hub_cameras_are_listed_with_a_hub_label_and_give_pictures(
    fake_cv2: type[FakeCapture],
) -> None:
    rows = {"cameras": [{"dev": "pc:Integrated Webcam", "name": "Integrated Webcam"}]}
    cameras = OpenCvCameras(HubCameras(BASE, fake_hub(rows)))
    try:
        listed = cameras.available()
        assert [c.label for c in listed] == ["Hub: Integrated Webcam"]
        assert listed[0].index >= HUB_CAMERA_INDEX_BASE
        jpeg = cameras.frame(listed[0].index, 20)
        assert jpeg.startswith(b"\xff\xd8")
        assert (
            f"{BASE}/api/dev/cam.stream?dev=pc%3AIntegrated%20Webcam",
            opencv_module.cv2.CAP_FFMPEG,
        ) in fake_cv2.opened
    finally:
        cameras.close()


def test_a_hub_camera_chosen_before_any_list_is_found_by_asking_the_hub(
    fake_cv2: type[FakeCapture],
) -> None:
    rows = {"cameras": [{"dev": "cam:9", "name": "Door"}]}
    number = stable_indexes(["cam:9"])["cam:9"]
    cameras = OpenCvCameras(HubCameras(BASE, fake_hub(rows)))
    try:
        assert cameras.frame(number, None).startswith(b"\xff\xd8")
    finally:
        cameras.close()


def test_an_unknown_hub_camera_or_a_hub_that_is_off_is_unavailable(
    fake_cv2: type[FakeCapture],
) -> None:
    asked: list[str] = []
    cameras = OpenCvCameras(HubCameras(BASE, fake_hub({"cameras": []}, asked)))
    with pytest.raises(CameraUnavailableError):
        cameras.frame(HUB_CAMERA_INDEX_BASE + 7, None)
    with pytest.raises(CameraUnavailableError):
        cameras.frame(HUB_CAMERA_INDEX_BASE + 7, None)
    assert len(asked) == 1  # a Hub with nothing to give is not asked for every picture


class _SlowCapture:
    """A camera that takes a moment to read and records when it is let go."""

    opened: ClassVar[list[_SlowCapture]] = []

    def __init__(self, source: object, *_: object) -> None:
        self.source = source
        self.released = False
        _SlowCapture.opened.append(self)

    def isOpened(self) -> bool:  # noqa: N802 - OpenCV's own name
        return True

    def set(self, *_: object) -> None:
        return None

    def read(self) -> tuple[bool, Any]:
        time.sleep(0.05)
        return True, np.zeros((4, 4, 3), dtype=np.uint8)

    def release(self) -> None:
        self.released = True


def test_close_returns_only_after_the_camera_is_released(monkeypatch: pytest.MonkeyPatch) -> None:
    _SlowCapture.opened = []
    monkeypatch.setattr(opencv_module.cv2, "VideoCapture", _SlowCapture)
    cameras = OpenCvCameras()
    cameras.frame(0, None)
    cameras.close()
    assert _SlowCapture.opened
    assert all(capture.released for capture in _SlowCapture.opened)


def test_a_reader_is_replaced_when_its_source_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    _SlowCapture.opened = []
    monkeypatch.setattr(opencv_module.cv2, "VideoCapture", _SlowCapture)
    cameras = OpenCvCameras()
    first = cameras._reader(7, "http://127.0.0.1:1/a")
    assert cameras._reader(7, "http://127.0.0.1:1/a") is first
    first.latest()
    second = cameras._reader(7, "http://127.0.0.1:1/b")
    assert second is not first
    assert _SlowCapture.opened[0].released
    second.latest()
    assert _SlowCapture.opened[-1].source == "http://127.0.0.1:1/b"
    cameras.close()
