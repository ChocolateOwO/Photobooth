"""A three-shot visit can download locally and retry a partly uploaded Drive folder."""

import io
import json
from email import policy
from email.parser import BytesParser
from urllib.parse import urlsplit
from urllib.request import Request

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from photobooth.container import Container
from photobooth.modules.delivery import drive
from photobooth.modules.delivery.qr import SegnoQrEncoder
from photobooth.modules.frames.builtin import builtin_frame_id
from tests.integration.test_booth_sessions import (
    SESSIONS,
    activate,
    booth,
    choose,
    photo,
    send,
    start,
)
from tests.integration.test_outputs_delivery import render


def test_three_shots_keep_five_downloads_and_retry_the_same_drive_folder(
    kiosk_client: TestClient, container: Container, monkeypatch: pytest.MonkeyPatch
) -> None:
    layout = "strip_2x6_single"
    admin, device = booth(kiosk_client, container)
    activate(kiosk_client, admin, enabled_layouts=[layout])
    session = start(kiosk_client, device)
    session_id = session["id"]
    endpoint = f"{SESSIONS}/{session_id}"
    chosen = choose(kiosk_client, device, session_id, builtin_frame_id("midnight", layout))
    assert chosen["expected_captures"] == 3
    for shot in range(1, 4):
        assert send(kiosk_client, device, session_id, shot, data=photo(shot)).status_code == 200
    assert kiosk_client.post(f"{endpoint}/finish", headers=device).status_code == 200
    rendered = render(kiosk_client, device, session_id)
    assert rendered.status_code == 200, rendered.text
    finished = rendered.json()
    assert len(finished["outputs"]) == 1

    names = ["photo-01.jpg", "photo-02.jpg", "photo-03.jpg", "framed-01.jpg", "animation.gif"]
    urls = [
        *(f"captures/{shot['capture_id']}.jpg" for shot in finished["shots"]),
        f"outputs/{finished['outputs'][0]['id']}.jpg",
        "animation.gif",
    ]
    downloads = {}
    for name, url in zip(names, urls, strict=True):
        response = kiosk_client.get(f"{endpoint}/{url}", headers=device)
        assert response.status_code == 200
        image = Image.open(io.BytesIO(response.content))
        assert image.format == ("GIF" if name == "animation.gif" else "JPEG")
        if name == "animation.gif":
            assert image.n_frames == 3
        downloads[name] = response.content

    drive.save_json(
        container.settings.config_dir / drive.DRIVE_CONFIG_NAME,
        {
            "client_id": "client",
            "client_secret": "SYNTHETIC-TEST-VALUE",  # a placeholder the secrets guard accepts
            "refresh_token": "refresh",
            "root_id": "studio-root",
        },
    )
    files: dict[str, tuple[str, bytes]] = {}
    folder_created = False
    shared = False
    allocations = 0

    def google(request: Request, operation: str) -> dict:
        nonlocal folder_created, shared, allocations
        path = urlsplit(request.full_url).path
        if operation == "authorization":
            return {"access_token": "access", "expires_in": 3600}
        assert request.get_header("Authorization") == "Bearer access"
        if operation == "allocate file IDs":
            allocations += 1
            return {"ids": ["visit-folder", *(f"image-{i}" for i in range(5))]}
        if operation == "check the existing studio folder":
            assert path.endswith("/studio-root")
            return {
                "mimeType": "application/vnd.google-apps.folder",
                "trashed": False,
                "shared": False,
            }
        if operation == "save file" and path.startswith("/upload/"):
            content_type = request.get_header("Content-type")
            assert request.data and content_type
            message = BytesParser(policy=policy.default).parsebytes(
                f"Content-Type: {content_type}\r\n\r\n".encode() + request.data
            )
            metadata, payload = [part.get_payload(decode=True) for part in message.iter_parts()]
            assert metadata and payload
            info = json.loads(metadata)
            assert info["parents"] == ["visit-folder"]
            if info["id"] in files:
                raise drive.DriveError("already uploaded", 409)
            files[info["id"]] = (info["name"], payload)
            if len(files) == 2:
                raise drive.DriveError("lost response", 503)
            return {}
        if operation == "save file":
            assert request.data
            info = json.loads(request.data)
            assert info["parents"] == ["studio-root"] and info["id"] == "visit-folder"
            if folder_created:
                raise drive.DriveError("already created", 409)
            folder_created = True
            return {}
        if operation == "check folder sharing":
            return {"permissions": []}
        if operation == "share this visit":
            assert dict(files.values()) == downloads
            assert path.endswith("/visit-folder/permissions")
            assert request.data and json.loads(request.data) == {
                "type": "anyone",
                "role": "reader",
                "allowFileDiscovery": False,
            }
            shared = True
            return {}
        assert operation == "get folder link"
        return {"resourceKey": "visit-key"}

    monkeypatch.setattr(drive, "_json_request", google)
    failed = kiosk_client.post(f"{endpoint}/delivery", headers=device)
    assert failed.status_code == 503
    assert not shared and len(files) == 2
    retried = kiosk_client.post(f"{endpoint}/delivery", headers=device)
    assert retried.status_code == 200, retried.text
    expected_link = "https://drive.google.com/drive/folders/visit-folder?resourcekey=visit-key"
    result = retried.json()
    assert result["url"] == expected_link and result["expires_at"] is None
    assert result["qr_svg"] == SegnoQrEncoder().svg(expected_link)
    assert kiosk_client.post(f"{endpoint}/delivery", headers=device).json() == result
    assert shared and allocations == 1
