"""The Hub camera list: one empty answer must not make the booth forget a camera that worked."""

from __future__ import annotations

from photobooth.modules.screen.hub import HubCamera
from photobooth.modules.screen.opencv import HUB_RETRY_SECONDS, OpenCvCameras


class _FlakyHub:
    def __init__(self, answers: list[list[HubCamera]]) -> None:
        self._answers = answers

    def list(self) -> list[HubCamera]:
        return self._answers.pop(0)


def test_empty_hub_answer_keeps_the_last_good_camera_list() -> None:
    camera = HubCamera("pc:Logitech BRIO", "Logitech BRIO", 150)
    cameras = OpenCvCameras(_FlakyHub([[camera], []]))  # type: ignore[arg-type]
    assert cameras._hub_cameras() == {150: camera}
    cameras._hub_asked_at -= HUB_RETRY_SECONDS + 1  # the short pause is over: ask the Hub again
    assert cameras._hub_cameras() == {150: camera}  # the Hub said nothing; the camera is kept
