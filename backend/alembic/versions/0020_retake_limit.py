"""Whether an event's retake number is per photo or for the whole visit.

Event Profiles get `retake_limit`: "per_photo" (each photo may be taken again that many times,
as before, so existing events keep working the same) or "total" (that many retakes for the
whole visit, shared by its photos).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0020_retake_limit"
down_revision = "0019_footer_logo"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Plain ALTER TABLE (no table rebuild): the rows that point at a profile stay as they are.
    op.add_column(
        "event_profiles",
        sa.Column("retake_limit", sa.String(16), nullable=False, server_default="per_photo"),
    )


def downgrade() -> None:
    op.drop_column("event_profiles", "retake_limit")
