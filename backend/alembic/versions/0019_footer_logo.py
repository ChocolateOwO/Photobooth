"""The client's mark in the band at the bottom of the booth screens.

Event Profiles get `footer_mode` (text, image or none), `footer_text` ("a Place on earth ." by
default, so every event starts with today's client and can change it), `footer_logo_asset_id` (an
uploaded logo) and `footer_height_pct` (the mark's height as a share of the screen, 4-16 %).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0019_footer_logo"
down_revision = "0018_booth_flow_and_frames"
branch_labels = None
depends_on = None

COLUMNS = ("footer_height_pct", "footer_logo_asset_id", "footer_text", "footer_mode")


def upgrade() -> None:
    # Plain ALTER TABLE (no table rebuild): the rows that point at a profile stay as they are.
    for column in (
        sa.Column("footer_mode", sa.String(8), nullable=False, server_default="text"),
        sa.Column(
            "footer_text", sa.String(60), nullable=False, server_default="a Place on earth ."
        ),
        # No foreign key: SQLite can add or drop such a column only by rebuilding the table.
        # Logos are never deleted by the app, and a missing one shows the words instead.
        sa.Column("footer_logo_asset_id", sa.String(36), nullable=True),
        sa.Column("footer_height_pct", sa.Integer(), nullable=False, server_default="10"),
    ):
        op.add_column("event_profiles", column)


def downgrade() -> None:
    for name in COLUMNS:
        op.drop_column("event_profiles", name)
