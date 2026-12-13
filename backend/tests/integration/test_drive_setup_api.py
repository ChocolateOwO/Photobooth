"""Connecting Google Drive from the admin page: signed-in organizers only, nothing secret back."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from photobooth.container import Container
from photobooth.modules.delivery.drive import DriveError
from photobooth.modules.delivery.drive_setup import LocalDriveSetup
from tests.integration.test_booth_sessions import booth

KEY = json.dumps({"installed": {"client_id": "id-1", "client_secret": "SYNTHETIC-TEST-VALUE"}})


def settle(setup: LocalDriveSetup) -> str:
    for _ in range(200):
        state = setup.status().state
        if state != "waiting":
            return state
        time.sleep(0.01)
    return "waiting"


def test_the_key_is_kept_and_the_sign_in_connects(tmp_path: Path) -> None:
    release = threading.Event()

    def fake(client: Path, config: Path, folder: str, on_link: Any) -> str:
        on_link("http://127.0.0.1:1/connect")
        release.wait(5)
        config.write_text(json.dumps({"root_id": "root1"}), encoding="utf-8")
        return ""

    setup = LocalDriveSetup(tmp_path, fake)
    waiting = setup.connect(KEY, "")
    assert (waiting.state, waiting.login_url) == ("waiting", "http://127.0.0.1:1/connect")
    assert (tmp_path / "google-drive-client.json").is_file()
    release.set()
    assert settle(setup) == "connected"
    assert setup.status().folder_url == "https://drive.google.com/drive/folders/root1"


def test_a_refused_sign_in_says_why_and_can_be_tried_again(tmp_path: Path) -> None:
    def fake(*_args: Any, **_kwargs: Any) -> str:
        raise DriveError("Google did not grant access (access_denied)")

    setup = LocalDriveSetup(tmp_path, fake)
    setup.connect(KEY, "")
    assert settle(setup) == "failed"
    assert "access_denied" in (setup.status().error or "")
    setup.connect("", "")  # the saved key is used again
    assert settle(setup) == "failed"


def test_the_routes_need_an_organizer_and_refuse_a_wrong_file(
    kiosk_client: TestClient, container: Container
) -> None:
    assert kiosk_client.get("/api/admin/drive").status_code == 401
    _admin, device = booth(kiosk_client, container)
    start = kiosk_client.get("/api/admin/drive", headers=device)
    assert start.json()["state"] == "off", start.text
    for body in (
        {"client_json": ""},
        {"client_json": "not json"},
        {"client_json": json.dumps({"web": {}})},
        {"client_json": KEY, "folder_url": "https://example.com/x"},
    ):
        answer = kiosk_client.post("/api/admin/drive/connect", json=body, headers=_admin)
        assert answer.status_code == 422, (body, answer.text)
        assert "SYNTHETIC-TEST-VALUE" not in answer.text
    assert not (container.settings.config_dir / "google-drive-client.json").exists()


def signed(root: str) -> Any:
    def fake(client: Path, config: Path, folder: str, on_link: Any) -> str:
        config.write_text(json.dumps({"root_id": root, "refresh_token": "t"}), encoding="utf-8")
        return ""

    return fake


def test_each_event_can_have_its_own_folder_and_the_account_can_be_changed(
    tmp_path: Path,
) -> None:
    setup = LocalDriveSetup(tmp_path, signed("main1"), lambda *_: None)
    setup.connect(KEY, "")
    assert settle(setup) == "connected"
    other = LocalDriveSetup(tmp_path, signed("wedding1"), lambda *_: None)
    other.set_event_folder("event-a", "https://drive.google.com/drive/folders/wedding1")
    assert settle(other) == "connected"
    status = other.status()
    assert status.event_folders == {"event-a": "https://drive.google.com/drive/folders/wedding1"}
    assert status.folder_url == "https://drive.google.com/drive/folders/main1"
    assert not (tmp_path / "google-drive-picking.json").exists()
    assert other.set_event_folder("event-a", "").event_folders == {}
    assert other.disconnect().state == "off"
    assert (tmp_path / "google-drive-client.json").is_file()


def test_a_folder_picked_with_another_account_is_not_kept(tmp_path: Path) -> None:
    setup = LocalDriveSetup(tmp_path, signed("main1"))
    setup.connect(KEY, "")
    assert settle(setup) == "connected"

    def refuse(*_: Any) -> None:
        raise DriveError("not visible")

    other = LocalDriveSetup(tmp_path, signed("w1"), refuse)
    other.set_event_folder("event-a", "https://drive.google.com/drive/folders/w1")
    assert settle(other) == "failed"
    assert "same Google account" in (other.status().error or "")
    assert other.status().event_folders == {}
