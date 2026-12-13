"""Install the expanded built-in frame collection without changing existing frames."""

from collections import defaultdict
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

from photobooth.modules.frames.builtin import BUILTIN_TEMPLATE_VERSION, additional_builtin_frames
from photobooth.modules.frames.seed import insert_packaged_frame
from photobooth.modules.frames.validator import PillowFrameValidator
from photobooth.modules.templates.repository import JsonTemplateRepository

revision = "0014_frame_collection"
down_revision = "0013_single_photo_strip"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    now = datetime.now(UTC).replace(tzinfo=None)
    templates = JsonTemplateRepository()
    validator = PillowFrameValidator()
    taken: dict[str, set[str]] = defaultdict(set)
    for key, name in conn.execute(sa.text("SELECT template_key, name FROM frame_assets")):
        taken[key].add(name)

    for frame in additional_builtin_frames():
        names = taken[frame.template_key]
        name = frame.name
        suffix = 1
        while name in names:
            tag = "APOE" if suffix == 1 else f"APOE {suffix}"
            name = f"{frame.name} ({tag})"
            suffix += 1
        data = frame.read()
        template = templates.get(frame.template_key, BUILTIN_TEMPLATE_VERSION)
        report = validator.validate(data, template)
        insert_packaged_frame(conn, frame, data, report, now, name=name)
        names.add(name)


def downgrade() -> None:
    conn = op.get_bind()
    for frame in additional_builtin_frames():
        media_id = conn.execute(
            sa.text("SELECT media_asset_id FROM frame_assets WHERE id = :id"),
            {"id": frame.id},
        ).scalar()
        conn.execute(sa.text("DELETE FROM frame_assets WHERE id = :id"), {"id": frame.id})
        if media_id is not None:
            conn.execute(
                sa.text(
                    "DELETE FROM media_assets WHERE id = :id AND NOT EXISTS "
                    "(SELECT 1 FROM frame_assets WHERE media_asset_id = :id)"
                ),
                {"id": media_id},
            )
