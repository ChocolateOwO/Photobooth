"""Insert validated, content-addressed built-in artwork during catalogue migrations."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime

import sqlalchemy as sa

from photobooth.modules.frames.builtin import (
    BUILTIN_NAMESPACE,
    BUILTIN_TEMPLATE_VERSION,
    BuiltinFrame,
)
from photobooth.modules.frames.domain import FrameValidationReport


def insert_packaged_frame(
    conn: sa.Connection,
    frame: BuiltinFrame,
    data: bytes,
    report: FrameValidationReport,
    now: datetime,
    *,
    name: str,
) -> None:
    sha = hashlib.sha256(data).hexdigest()
    existing = conn.execute(
        sa.text("SELECT id FROM media_assets WHERE kind = 'frame' AND sha256 = :sha"),
        {"sha": sha},
    ).scalar()
    media_id = existing or str(
        uuid.uuid5(BUILTIN_NAMESPACE, f"media/{frame.family.id}/{frame.template_key}")
    )
    if existing is None:
        conn.execute(
            sa.text(
                "INSERT INTO media_assets (id, kind, storage_key, mime, width, height, bytes, "
                "sha256, created_at) VALUES (:id, 'frame', :key, 'image/png', :w, :h, :b, "
                ":sha, "
                ":at)"
            ),
            {
                "id": media_id,
                "key": f"assets/frame/{sha[:2]}/{sha}.png",
                "w": report.width,
                "h": report.height,
                "b": len(data),
                "sha": sha,
                "at": now,
            },
        )
    conn.execute(
        sa.text(
            "INSERT INTO frame_assets (id, media_asset_id, template_key, template_version, "
            "name, status, report, created_at, updated_at, builtin, family) VALUES (:id, "
            ":media, :key, "
            ":version, :name, 'valid', :report, :at, :at, 1, :family)"
        ),
        {
            "id": frame.id,
            "media": media_id,
            "key": frame.template_key,
            "version": BUILTIN_TEMPLATE_VERSION,
            "name": name,
            "report": json.dumps(
                {
                    "warnings": list(report.warnings),
                    "width": report.width,
                    "height": report.height,
                    "slot_transparency": [round(v, 4) for v in report.slot_transparency],
                }
            ),
            "at": now,
            "family": frame.family.id,
        },
    )
