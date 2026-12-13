"""The studio's own name: shown on the start page and in Admin, changed in Admin."""

from __future__ import annotations

from fastapi.testclient import TestClient

from photobooth.container import Container
from tests.integration.admin_support import login


def test_the_studio_name_starts_as_apoe_and_can_be_renamed(
    kiosk_client: TestClient, container: Container
) -> None:
    assert kiosk_client.get("/api/brand").json() == {"name": "APOE", "tagline": "PHOTOBOOTH"}

    headers = login(kiosk_client, container)
    response = kiosk_client.put(
        "/api/admin/brand", json={"name": "  Happy Snap ", "tagline": "Studio"}, headers=headers
    )
    assert response.status_code == 200
    assert response.json() == {"name": "Happy Snap", "tagline": "Studio"}
    assert kiosk_client.get("/api/brand").json() == {"name": "Happy Snap", "tagline": "Studio"}

    # The second line may be left empty; the name may not.
    assert kiosk_client.put(
        "/api/admin/brand", json={"name": "Snap", "tagline": ""}, headers=headers
    ).json() == {"name": "Snap", "tagline": ""}
    assert (
        kiosk_client.put(
            "/api/admin/brand", json={"name": "   ", "tagline": ""}, headers=headers
        ).status_code
        == 422
    )
    assert (
        kiosk_client.put("/api/admin/brand", json={"name": "x" * 41}, headers=headers).status_code
        == 422
    )


def test_only_an_organizer_renames_the_studio(kiosk_client: TestClient) -> None:
    assert kiosk_client.put("/api/admin/brand", json={"name": "Mine"}).status_code in (401, 403)
