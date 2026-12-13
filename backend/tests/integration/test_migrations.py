"""Alembic upgrade/downgrade on empty and seeded databases in a Thai-character path."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from photobooth.core.migrations import ALEMBIC_INI, BACKEND_ROOT, Migrator


def _tables(db: Path) -> set[str]:
    with sqlite3.connect(db) as conn:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return {r[0] for r in rows}


def _all_revisions() -> list[str]:
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    script = ScriptDirectory.from_config(config)
    return [rev.revision for rev in reversed(list(script.walk_revisions()))]


def test_single_linear_head_is_baseline() -> None:
    assert _all_revisions() == [
        "0001_baseline",
        "0002_admin_profiles",
        "0003_frames",
        "0004_builtin_frames_themes",
        "0005_available_frames",
        "0006_photo_sizes_countdown",
        "0007_booth_sessions",
        "0008_test_sessions",
        "0009_outputs_delivery",
        "0010_activity_log",
        "0011_retention",
        "0012_policy_per_event",
        "0013_single_photo_strip",
        "0014_frame_collection",
        "0015_couple_collection",
        "0016_christmas_frames",
        "0017_anniversary_frames",
        "0018_booth_flow_and_frames",
        "0019_footer_logo",
        "0020_retake_limit",
    ]
    migrator = Migrator(Path("unused.sqlite"))
    assert migrator.head_revision() == _all_revisions()[-1]


def test_upgrade_and_downgrade_empty_database_in_thai_path(thai_root: Path) -> None:
    db = thai_root / "ฐานข้อมูล" / "photobooth.sqlite"
    migrator = Migrator(db)
    migrator.upgrade("head")
    assert "app_meta" in _tables(db)
    assert migrator.current_revision() == migrator.head_revision()

    migrator.downgrade("base")
    assert "app_meta" not in _tables(db)
    assert migrator.current_revision() is None

    migrator.upgrade("head")
    assert "app_meta" in _tables(db)


def test_each_revision_steps_up_and_down_with_seeded_data(thai_root: Path) -> None:
    db = thai_root / "seeded.sqlite"
    migrator = Migrator(db)
    for revision in _all_revisions():
        migrator.upgrade(revision)
        with sqlite3.connect(db) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO app_meta (key, value) VALUES (?, ?)",
                (f"seed-{revision}", "ข้อมูลทดสอบ"),
            )
        migrator.downgrade("-1")
        migrator.upgrade(revision)
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT OR REPLACE INTO app_meta (key, value) VALUES ('instance', 'sandbox')")
        conn.commit()
        count = conn.execute("SELECT COUNT(*) FROM app_meta").fetchone()[0]
    assert count >= 1
    migrator.downgrade("base")
    assert _tables(db) <= {"alembic_version"}
