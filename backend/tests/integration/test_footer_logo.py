"""The client's mark in the band at the bottom of the booth: words, a picture, or nothing."""

from __future__ import annotations

import io

from fastapi.testclient import TestClient
from PIL import Image

from photobooth.container import Container
from tests.integration.admin_support import login
from tests.integration.test_profile_sizes import MENU, PROFILES, activate, body, put


def _logo() -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", (600, 120), (200, 30, 60, 255)).save(out, format="PNG")
    return out.getvalue()


def test_every_event_starts_with_the_words_and_can_change_or_remove_them(
    kiosk_client: TestClient, container: Container
) -> None:
    headers = login(kiosk_client, container)
    profile = kiosk_client.post(PROFILES, json=body(), headers=headers).json()
    settings = profile["settings"]
    assert (settings["footer_mode"], settings["footer_text"]) == ("text", "a Place on earth .")
    assert settings["footer_height_pct"] == 10
    assert activate(kiosk_client, headers, profile).status_code == 200
    assert kiosk_client.get(MENU).json()["footer"] == {
        "mode": "text",
        "text": "a Place on earth .",
        "image_url": None,
        "height_pct": 10,
    }

    profile = kiosk_client.get(f"{PROFILES}/{profile['id']}", headers=headers).json()
    renamed = put(kiosk_client, headers, profile, footer_text="Another client", footer_height_pct=6)
    assert renamed.status_code == 200, renamed.text
    footer = kiosk_client.get(MENU).json()["footer"]
    assert (footer["text"], footer["height_pct"]) == ("Another client", 6)

    removed = put(kiosk_client, headers, renamed.json(), footer_mode="none")
    assert removed.status_code == 200, removed.text
    assert kiosk_client.get(MENU).json()["footer"]["mode"] == "none"

    too_big = put(kiosk_client, headers, removed.json(), footer_height_pct=30)
    assert too_big.status_code == 422


def test_an_uploaded_logo_is_shown_in_the_band(
    kiosk_client: TestClient, container: Container
) -> None:
    headers = login(kiosk_client, container)
    logo = kiosk_client.post(
        "/api/admin/assets",
        data={"kind": "logo"},
        files={"file": ("mark.png", _logo(), "image/png")},
        headers=headers,
    ).json()
    profile = kiosk_client.post(PROFILES, json=body(), headers=headers).json()
    assert activate(kiosk_client, headers, profile).status_code == 200
    profile = kiosk_client.get(f"{PROFILES}/{profile['id']}", headers=headers).json()

    without = put(kiosk_client, headers, profile, footer_mode="image")
    assert without.status_code == 422  # a picture is needed for this choice

    shown = put(
        kiosk_client, headers, profile, footer_mode="image", footer_logo_asset_id=logo["id"]
    )
    assert shown.status_code == 200, shown.text
    footer = kiosk_client.get(MENU).json()["footer"]
    assert footer["mode"] == "image" and footer["image_url"].startswith("/api/booth/start/footer")
    picture = kiosk_client.get(footer["image_url"])
    assert picture.status_code == 200
    assert picture.headers["content-type"] == "image/png"
