"""Built-in frame library: present on fresh setup, valid for its layout, read-only, restorable."""

from __future__ import annotations

import hashlib
from typing import Any

import pytest
from fastapi.testclient import TestClient

from photobooth.container import Container
from photobooth.modules.frames.builtin import (
    ANNIVERSARY_FAMILIES,
    CHRISTMAS_FAMILIES,
    CHRISTMAS_VARIANTS,
    COUPLE_FAMILIES,
    FAMILIES,
    LAYOUTS,
    NEW_FAMILIES,
    SINGLE_STRIP,
    builtin_frame_id,
    builtin_frames,
    christmas_anniversary_frames,
    christmas_builtin_frames,
    library_frames,
)
from photobooth.modules.frames.validator import PillowFrameValidator
from photobooth.modules.storage.domain import StorageKey
from photobooth.modules.templates.repository import JsonTemplateRepository
from tests.integration.admin_support import login
from tests.unit.test_frame_validator import frame_png

TEMPLATES = {t.key: t for t in JsonTemplateRepository().latest()}
BASE = "/api/admin/frames"


def _builtin(frames: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [frame for frame in frames if frame["builtin"]]


@pytest.mark.parametrize("frame", builtin_frames(), ids=lambda f: f"{f.family.id}/{f.template_key}")
def test_every_packaged_frame_is_valid_for_its_layout(frame: Any) -> None:
    template = TEMPLATES[frame.template_key]
    report = PillowFrameValidator().validate(frame.read(), template)
    assert (report.width, report.height) == (template.width_px, template.height_px)
    new_families = ANNIVERSARY_FAMILIES + CHRISTMAS_VARIANTS
    minimum = template.frame_rules.slot_min_transparency if frame.family in new_families else 1.0
    assert all(ratio >= minimum for ratio in report.slot_transparency)
    assert report.warnings == ()


def test_each_frame_family_covers_every_layout() -> None:
    assert len(FAMILIES) >= 3
    assert {f.name for f in FAMILIES} >= {"Minimal Light", "Midnight", "Celebration Gold"}
    assert {(f.family.id, f.template_key) for f in builtin_frames()} == {
        (family.id, key)
        for family in FAMILIES + NEW_FAMILIES + COUPLE_FAMILIES
        for key in (*LAYOUTS, SINGLE_STRIP)
    } | {(family.id, family.id) for family in CHRISTMAS_FAMILIES + ANNIVERSARY_FAMILIES} | {
        (variant.id, original.id)
        for variant, original in zip(CHRISTMAS_VARIANTS, CHRISTMAS_FAMILIES, strict=True)
    }
    assert set(TEMPLATES) == {*LAYOUTS, SINGLE_STRIP} | {
        f.id for f in CHRISTMAS_FAMILIES + ANNIVERSARY_FAMILIES
    }
    ids = [f.id for f in builtin_frames()]
    assert len(set(ids)) == len(ids)  # fixed, distinct ids
    assert builtin_frame_id("midnight", "strip_2x6") == builtin_frame_id("midnight", "strip_2x6")


def test_fresh_setup_lists_every_builtin_frame_with_its_file_and_sample(
    kiosk_client: TestClient, container: Container
) -> None:
    login(kiosk_client, container)
    everything = kiosk_client.get(BASE).json()
    listed = _builtin(everything)
    assert len(listed) == len(library_frames())
    by_id = {frame["id"]: frame for frame in listed}
    for builtin in library_frames():
        frame = by_id[builtin.id]
        assert frame["name"] == builtin.family.name and frame["family"] == builtin.family.id
        assert frame["template_key"] == builtin.template_key and frame["status"] == "valid"
        data = builtin.read()
        assert frame["sha256"] == hashlib.sha256(data).hexdigest()
        content = kiosk_client.get(f"{BASE}/{frame['id']}/content")
        assert content.status_code == 200 and content.content == data
    single = by_id[builtin_frame_id("midnight", "strip_2x6_single")]
    original = by_id[builtin_frame_id("midnight", "strip_2x6")]
    assert single["status"] == "valid" and single["template_key"] == "strip_2x6_single"
    assert single["sha256"] == original["sha256"]
    single_data = kiosk_client.get(f"{BASE}/{single['id']}/content").content
    assert PillowFrameValidator().validate(
        single_data, TEMPLATES["strip_2x6_single"]
    ).slot_transparency == (1.0, 1.0, 1.0)
    # Built-ins come first in every layout.
    strip = kiosk_client.get(f"{BASE}?template_key=strip_2x6").json()
    assert [f["builtin"] for f in strip] == [True] * len(FAMILIES + NEW_FAMILIES + COUPLE_FAMILIES)
    sample = kiosk_client.get(
        f"{BASE}/{builtin_frame_id('celebration_gold', 'print_4x6')}/preview/1.jpg"
    )
    assert sample.status_code == 200 and sample.content.startswith(b"\xff\xd8")


def test_builtin_frames_can_be_renamed_and_replaced_but_not_deleted(
    kiosk_client: TestClient, container: Container
) -> None:
    headers = login(kiosk_client, container)
    frame_id = builtin_frame_id("midnight", "strip_2x6")
    renamed = kiosk_client.put(f"{BASE}/{frame_id}/name", json={"name": "Mine"}, headers=headers)
    assert renamed.status_code == 200 and renamed.json()["name"] == "Mine"
    assert renamed.json()["builtin"] is True
    deleted = kiosk_client.delete(f"{BASE}/{frame_id}", headers=headers)
    assert deleted.status_code == 409
    picture = frame_png(TEMPLATES["strip_2x6"])
    replaced = kiosk_client.post(
        f"{BASE}/{frame_id}/replace",
        files={"file": ("f.png", picture, "image/png")},
        headers=headers,
    )
    assert replaced.status_code == 200, replaced.text
    # With the admin's own picture it is the admin's frame, and start-up leaves it alone.
    assert replaced.json()["builtin"] is False
    assert kiosk_client.get(f"{BASE}/{frame_id}/content").content == picture
    container.restore_builtin_files()
    assert kiosk_client.get(f"{BASE}/{frame_id}/content").content == picture


def test_christmas_frames_are_event_frames_with_plain_names(
    kiosk_client: TestClient, container: Container
) -> None:
    login(kiosk_client, container)
    by_id = {frame["id"]: frame for frame in kiosk_client.get(BASE).json()}
    for old in christmas_builtin_frames():
        assert old.id not in by_id  # the first, wrong designs are gone
    for frame in christmas_anniversary_frames():
        listed = by_id[frame.id]
        assert listed["builtin"] is False
        assert "(New)" not in listed["name"] and listed["name"] == frame.family.name


def test_uploaded_frames_stay_editable_next_to_builtins(
    kiosk_client: TestClient, container: Container
) -> None:
    headers = login(kiosk_client, container)
    clash = kiosk_client.post(
        BASE,
        data={"template_key": "strip_2x6", "name": "Midnight"},
        files={"file": ("f.png", frame_png(TEMPLATES["strip_2x6"]), "image/png")},
        headers=headers,
    )
    assert clash.status_code == 422 and "already exists" in clash.json()["detail"]
    mine = kiosk_client.post(
        BASE,
        data={"template_key": "strip_2x6", "name": "My frame"},
        files={"file": ("f.png", frame_png(TEMPLATES["strip_2x6"]), "image/png")},
        headers=headers,
    ).json()
    assert mine["builtin"] is False
    assert kiosk_client.delete(f"{BASE}/{mine['id']}", headers=headers).status_code == 204


def test_missing_builtin_files_are_restored_and_a_bad_package_is_refused(
    container: Container,
) -> None:
    frame = next(iter(builtin_frames()))
    stored = container.frame_service.get(frame.id)
    key = StorageKey(container.asset_service.get(stored.media_asset_id).storage_key)
    container.storage.delete(key)
    assert not container.storage.exists(key)
    assert container.restore_builtin_files() == 1
    assert container.storage.get(key) == frame.read()
    assert container.restore_builtin_files() == 0  # idempotent

    class Damaged:
        id = frame.id

        @staticmethod
        def read() -> bytes:
            return b"tampered"

    container.storage.delete(key)
    with pytest.raises(Exception, match="does not match"):
        container.frame_service.ensure_builtin_files((Damaged(),))  # type: ignore[arg-type]
    assert not container.storage.exists(key)
