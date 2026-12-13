"""Offer a three-shot strip using the existing Midnight 2x6 artwork."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from photobooth.modules.frames.builtin import builtin_frame_id

revision = "0013_single_photo_strip"
down_revision = "0012_policy_per_event"
branch_labels = None
depends_on = None

_LAYOUT = "strip_2x6_single"
_FRAME_ID = builtin_frame_id("midnight", _LAYOUT)


def upgrade() -> None:
    op.get_bind().execute(
        sa.text(
            "INSERT INTO frame_assets (id, media_asset_id, template_key, template_version, name, "
            "status, report, created_at, updated_at, builtin, family) "
            "SELECT :new, media_asset_id, :layout, template_version, name, status, report, "
            "created_at, updated_at, builtin, family FROM frame_assets WHERE id = :original"
        ),
        {
            "new": _FRAME_ID,
            "layout": _LAYOUT,
            "original": builtin_frame_id("midnight", "strip_2x6"),
        },
    )


def downgrade() -> None:
    op.get_bind().execute(sa.text("DELETE FROM frame_assets WHERE id = :id"), {"id": _FRAME_ID})
