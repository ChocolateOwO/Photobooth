"""Install 13 Christmas Anniversary designs without replacing existing frames."""

import hashlib
from collections import defaultdict
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

from photobooth.modules.frames.builtin import BUILTIN_TEMPLATE_VERSION, christmas_anniversary_frames
from photobooth.modules.frames.seed import insert_packaged_frame
from photobooth.modules.frames.validator import PillowFrameValidator
from photobooth.modules.templates.repository import JsonTemplateRepository

revision = "0017_anniversary_frames"
down_revision = "0016_christmas_frames"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    now = datetime.now(UTC).replace(tzinfo=None)
    templates = JsonTemplateRepository()
    validator = PillowFrameValidator()
    taken: dict[str, dict[str, str]] = defaultdict(dict)
    for key, name, sha in conn.execute(
        sa.text(
            "SELECT f.template_key, f.name, a.sha256 FROM frame_assets f "
            "JOIN media_assets a ON a.id = f.media_asset_id"
        )
    ):
        taken[key][name] = sha

    for frame in christmas_anniversary_frames():
        names = taken[frame.template_key]
        data = frame.read()
        sha = hashlib.sha256(data).hexdigest()
        if names.get(frame.name) == sha:
            continue
        name = frame.name
        suffix = 1
        while name in names:
            tag = "APOE" if suffix == 1 else f"APOE {suffix}"
            name = f"{frame.name} ({tag})"
            suffix += 1
        template = templates.get(frame.template_key, BUILTIN_TEMPLATE_VERSION)
        report = validator.validate(data, template)
        insert_packaged_frame(conn, frame, data, report, now, name=name)
        names[name] = sha


def downgrade() -> None:
    conn = op.get_bind()
    for frame in christmas_anniversary_frames():
        media_id = conn.execute(
            sa.text("SELECT media_asset_id FROM frame_assets WHERE id = :id AND builtin = 1"),
            {"id": frame.id},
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
