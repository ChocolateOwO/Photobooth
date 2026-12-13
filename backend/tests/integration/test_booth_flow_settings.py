"""Event choices for the photo flow, frames an event hides, and frames uploaded at any size."""

from __future__ import annotations

import io

from fastapi.testclient import TestClient
from PIL import Image

from photobooth.container import Container
from photobooth.modules.frames.builtin import builtin_frame_id
from tests.integration.admin_support import login
from tests.integration.test_profile_sizes import FRAMES, PROFILES, activate, body, menu_ids, put


def test_new_profiles_start_with_the_default_flow_and_keep_what_is_chosen(
    kiosk_client: TestClient, container: Container
) -> None:
    headers = login(kiosk_client, container)
    profile = kiosk_client.post(PROFILES, json=body(), headers=headers).json()
    settings = profile["settings"]
    assert settings["shot_advance"] == "first"
    assert settings["decorate_seconds"] == 300
    assert settings["retakes_per_photo"] == 2
    assert settings["retake_limit"] == "per_photo"
    assert settings["hidden_frames"] == []

    changed = put(
        kiosk_client,
        headers,
        profile,
        shot_advance="tap",
        decorate_seconds=240,
        retakes_per_photo=2,
    )
    assert changed.status_code == 200, changed.text
    kept = changed.json()["settings"]
    assert (kept["shot_advance"], kept["decorate_seconds"], kept["retakes_per_photo"]) == (
        "tap",
        240,
        2,
    )
    too_short = put(kiosk_client, headers, changed.json(), decorate_seconds=5)
    assert too_short.status_code == 422

    first = put(kiosk_client, headers, changed.json(), shot_advance="first")
    assert first.status_code == 200, first.text
    assert first.json()["settings"]["shot_advance"] == "first"
    unknown = put(kiosk_client, headers, first.json(), shot_advance="sometimes")
    assert unknown.status_code == 422

    total = put(kiosk_client, headers, first.json(), retake_limit="total")
    assert total.status_code == 200, total.text
    assert total.json()["settings"]["retake_limit"] == "total"
    assert put(kiosk_client, headers, total.json(), retake_limit="each").status_code == 422


def test_a_hidden_frame_stays_in_the_library_but_leaves_this_event(
    kiosk_client: TestClient, container: Container
) -> None:
    headers = login(kiosk_client, container)
    profile = kiosk_client.post(
        PROFILES, json=body(enabled_layouts=["strip_2x6"]), headers=headers
    ).json()
    assert activate(kiosk_client, headers, profile).status_code == 200
    midnight = builtin_frame_id("midnight", "strip_2x6")
    assert midnight in menu_ids(kiosk_client)

    profile = kiosk_client.get(f"{PROFILES}/{profile['id']}", headers=headers).json()
    hidden = put(kiosk_client, headers, profile, hidden_frames=[midnight])
    assert hidden.status_code == 200, hidden.text
    assert midnight not in menu_ids(kiosk_client)
    assert kiosk_client.get(f"{FRAMES}/{midnight}", headers=headers).status_code == 200


def _any_size_frame(width: int, height: int, holes: list[tuple[int, int, int, int]]) -> bytes:
    image = Image.new("RGBA", (width, height), (30, 60, 120, 255))
    for x, y, w, h in holes:
        image.paste((0, 0, 0, 0), (x, y, x + w, y + h))
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def test_a_frame_of_any_size_brings_its_own_photo_size(
    kiosk_client: TestClient, container: Container
) -> None:
    headers = login(kiosk_client, container)
    # Two photos side by side over one wide photo, on an odd-sized canvas.
    holes = [(40, 40, 300, 200), (380, 44, 300, 196), (40, 300, 640, 300)]
    picture = _any_size_frame(720, 700, holes)
    uploaded = kiosk_client.post(
        FRAMES,
        data={"template_key": "auto", "name": "Party"},
        files={"file": ("party.png", picture, "image/png")},
        headers=headers,
    )
    assert uploaded.status_code == 201, uploaded.text
    key = uploaded.json()["template_key"]
    assert key.startswith("custom_")

    spec = kiosk_client.get(f"/api/templates/{key}").json()
    assert (spec["width_px"], spec["height_px"]) == (720, 700)
    assert spec["captures_per_session"] == 3
    assert [(s["x"], s["y"], s["w"], s["h"]) for s in spec["slots"]] == holes
    assert spec["name"] == "Party (3 shots)"

    # The new size can be offered by an event like any other.
    profile = kiosk_client.post(PROFILES, json=body(enabled_layouts=[key]), headers=headers).json()
    assert activate(kiosk_client, headers, profile).status_code == 200
    assert menu_ids(kiosk_client) == [uploaded.json()["id"]]


def test_a_frame_without_a_clear_hole_is_refused(
    kiosk_client: TestClient, container: Container
) -> None:
    headers = login(kiosk_client, container)
    solid = _any_size_frame(500, 500, [])
    refused = kiosk_client.post(
        FRAMES,
        data={"template_key": "auto", "name": "Solid"},
        files={"file": ("solid.png", solid, "image/png")},
        headers=headers,
    )
    assert refused.status_code == 422
    assert "No photo area" in refused.json()["detail"]
