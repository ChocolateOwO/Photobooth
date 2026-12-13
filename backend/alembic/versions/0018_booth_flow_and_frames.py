"""Event choices for the photo flow, and a cleaner frame library.

Event Profiles get: how each photo starts (`shot_advance`: by itself, or when the guest presses
Start), how many times one photo may be taken again (`retakes_per_photo`), how long a guest may
decorate (`decorate_seconds`, 300 by default) and which frames of their photo sizes they hide
(`hidden_frames`, a JSON list of frame ids).

Frames: the first seven Christmas designs were drawn wrong and are removed; their corrected
versions take the plain names (no "(New)"). Christmas frames are event frames, not part of the
built-in library, so they become ordinary frames the admin can rename, replace or delete.

`custom_templates` keeps the photo layouts the admin makes from a frame of any size.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from photobooth.modules.frames.builtin import (
    CHRISTMAS_VARIANTS,
    builtin_frame_id,
    christmas_builtin_frames,
)

revision = "0018_booth_flow_and_frames"
down_revision = "0017_anniversary_frames"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Plain ALTER TABLE (no table rebuild): the rows that point at a profile stay as they are.
    for column in (
        sa.Column("retakes_per_photo", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("shot_advance", sa.String(8), nullable=False, server_default="auto"),
        sa.Column("decorate_seconds", sa.Integer(), nullable=False, server_default="300"),
        sa.Column("hidden_frames", sa.Text(), nullable=False, server_default="[]"),
    ):
        op.add_column("event_profiles", column)

    conn = op.get_bind()
    for frame in christmas_builtin_frames():
        media_id = conn.execute(
            sa.text("SELECT media_asset_id FROM frame_assets WHERE id = :id"), {"id": frame.id}
        ).scalar()
        if media_id is None:
            continue
        conn.execute(sa.text("DELETE FROM frame_assets WHERE id = :id"), {"id": frame.id})
        conn.execute(
            sa.text(
                "DELETE FROM media_assets WHERE id = :id AND NOT EXISTS "
                "(SELECT 1 FROM frame_assets WHERE media_asset_id = :id)"
            ),
            {"id": media_id},
        )
    for family, original in zip(CHRISTMAS_VARIANTS, christmas_builtin_frames(), strict=True):
        variant_id = builtin_frame_id(family.id, original.template_key)
        taken = conn.execute(
            sa.text(
                "SELECT 1 FROM frame_assets WHERE template_key = :key AND name = :name "
                "AND id != :id"
            ),
            {"key": original.template_key, "name": family.name, "id": variant_id},
        ).scalar()
        if not taken:
            conn.execute(
                sa.text("UPDATE frame_assets SET name = :name WHERE id = :id"),
                {"name": family.name, "id": variant_id},
            )
    # Christmas frames are event frames: the admin manages them like uploaded ones.
    conn.execute(
        sa.text("UPDATE frame_assets SET builtin = 0 WHERE substr(template_key, 1, 5) = 'xmas_'")
    )

    op.create_table(
        "custom_templates",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("definition", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    # The library changes stay (the removed pictures are not brought back); the new event
    # choices and the custom layouts table go.
    op.drop_table("custom_templates")
    # The Christmas frames are built-in again, as the earlier migrations that remove them expect.
    op.execute("UPDATE frame_assets SET builtin = 1 WHERE substr(template_key, 1, 5) = 'xmas_'")
    # Plain DROP COLUMN (no table rebuild, which would cascade to the profile's sizes).
    for name in ("hidden_frames", "decorate_seconds", "shot_advance", "retakes_per_photo"):
        op.drop_column("event_profiles", name)
