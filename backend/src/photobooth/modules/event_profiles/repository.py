"""SQLAlchemy EventProfileRepository.

Invariants enforced by the database, not only by the service:
- at most one active profile (partial unique index on is_active where is_active = 1);
- live profile names are unique case-insensitively (partial unique index on name_key);
- a deleted profile is never active (check constraint);
- the countdown is a whole number of seconds from 1 to 10 (check constraint);
- logo/background rows can not be removed while a profile references them (FK RESTRICT).
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, cast

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    CursorResult,
    Engine,
    ForeignKey,
    Index,
    Integer,
    Result,
    String,
    Text,
    UniqueConstraint,
    delete,
    func,
    insert,
    select,
    text,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship, sessionmaker

from photobooth.core.db import Base, UtcDateTime
from photobooth.modules.event_profiles.domain import (
    DECORATE_SECONDS,
    FOOTER_HEIGHT_PCT,
    FOOTER_TEXT,
    NO_SIZES_FOR_ACTIVE,
    RETAKES_PER_PHOTO,
    DeliveryMode,
    EventProfile,
    EventProfileRepository,
    FooterMode,
    ProfileConflictError,
    ProfileNotFoundError,
    ProfileSettings,
    ProfileValidationError,
    RetakeLimit,
    RetakeMode,
    ShotAdvance,
)
from photobooth.modules.themes.domain import EventTheme, ThemeSource


class EventProfileLayoutRow(Base):
    """A photo size (layout) participants may use in this profile, at its display position.

    Every valid frame of an enabled layout is offered at the booth, so frames are never linked to
    profiles one by one (uploading, renaming, replacing or deleting a frame needs no profile
    edit). The unique position keeps the order unambiguous.
    """

    __tablename__ = "event_profile_layouts"
    __table_args__ = (
        UniqueConstraint("profile_id", "position", name="uq_event_profile_layout_position"),
        CheckConstraint("position >= 0", name="ck_event_profile_layout_position"),
    )

    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("event_profiles.id", ondelete="CASCADE"), primary_key=True
    )
    template_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)


class EventProfileRow(Base):
    __tablename__ = "event_profiles"
    __table_args__ = (
        CheckConstraint(
            "countdown_seconds BETWEEN 1 AND 10", name="ck_event_profiles_countdown_range"
        ),
        CheckConstraint(
            "inactivity_timeout_s BETWEEN 30 AND 900", name="ck_event_profiles_inactivity_range"
        ),
        CheckConstraint(
            "NOT (is_active = 1 AND deleted_at IS NOT NULL)",
            name="ck_event_profiles_deleted_not_active",
        ),
        CheckConstraint("revision >= 1", name="ck_event_profiles_revision_positive"),
        Index(
            "uq_event_profiles_live_name",
            "name_key",
            unique=True,
            sqlite_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_event_profiles_single_active",
            "is_active",
            unique=True,
            sqlite_where=text("is_active = 1"),
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    name_key: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    subtitle: Mapped[str] = mapped_column(String(240), nullable=False)
    start_button_text: Mapped[str] = mapped_column(String(40), nullable=False)
    logo_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("media_assets.id", ondelete="RESTRICT"), nullable=True
    )
    background_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("media_assets.id", ondelete="RESTRICT"), nullable=True
    )
    theme: Mapped[str] = mapped_column(Text, nullable=False)  # JSON, see _theme_json
    countdown_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    mirror: Mapped[bool] = mapped_column(Boolean, nullable=False)
    inactivity_timeout_s: Mapped[int] = mapped_column(Integer, nullable=False)
    retake_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    # Migration 0018: how photos start, decorating time, retakes, frames this event hides.
    # The server defaults stay as migration 0018 wrote them; new profiles get the
    # domain defaults (2 retakes, Start once then auto) from the application.
    retakes_per_photo: Mapped[int] = mapped_column(
        Integer, nullable=False, default=RETAKES_PER_PHOTO, server_default="4"
    )
    shot_advance: Mapped[str] = mapped_column(
        String(8), nullable=False, default="first", server_default="auto"
    )
    # Migration 0020: whether the retake number is per photo or for the whole visit.
    retake_limit: Mapped[str] = mapped_column(
        String(16), nullable=False, default="per_photo", server_default="per_photo"
    )
    decorate_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=DECORATE_SECONDS, server_default=str(DECORATE_SECONDS)
    )
    hidden_frames: Mapped[str] = mapped_column(
        Text, nullable=False, default="[]", server_default="[]"
    )
    # Migration 0019: the client's mark in the band at the bottom of the booth screens.
    footer_mode: Mapped[str] = mapped_column(
        String(8), nullable=False, default="text", server_default="text"
    )
    footer_text: Mapped[str] = mapped_column(
        String(60), nullable=False, default=FOOTER_TEXT, server_default=FOOTER_TEXT
    )
    # No foreign key (added without a table rebuild); a missing logo shows the words instead.
    footer_logo_asset_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    footer_height_pct: Mapped[int] = mapped_column(
        Integer, nullable=False, default=FOOTER_HEIGHT_PCT, server_default=str(FOOTER_HEIGHT_PCT)
    )
    delivery_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    allow_surprise_me: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # The retention policy its visits keep (migration 0012; checked by the application).
    retention_policy_id: Mapped[str] = mapped_column(
        String(36), nullable=False, default="", server_default=""
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime(), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(UtcDateTime(), nullable=True)

    layouts: Mapped[list[EventProfileLayoutRow]] = relationship(
        order_by=EventProfileLayoutRow.position,
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )

    def apply(self, settings: ProfileSettings) -> None:
        self.name = settings.name
        self.name_key = settings.name_key
        self.title = settings.title
        self.subtitle = settings.subtitle
        self.start_button_text = settings.start_button_text
        self.logo_asset_id = settings.logo_asset_id
        self.background_asset_id = settings.background_asset_id
        self.theme = _theme_json(settings.theme)
        self.countdown_seconds = settings.countdown_seconds
        self.mirror = settings.mirror
        self.inactivity_timeout_s = settings.inactivity_timeout_s
        self.retake_mode = settings.retake_mode.value
        self.retakes_per_photo = settings.retakes_per_photo
        self.retake_limit = settings.retake_limit.value
        self.shot_advance = settings.shot_advance.value
        self.decorate_seconds = settings.decorate_seconds
        self.hidden_frames = json.dumps(list(settings.hidden_frames))
        self.footer_mode = settings.footer_mode.value
        self.footer_text = settings.footer_text
        self.footer_logo_asset_id = settings.footer_logo_asset_id
        self.footer_height_pct = settings.footer_height_pct
        self.delivery_mode = settings.delivery_mode.value
        self.allow_surprise_me = settings.allow_surprise_me
        self.retention_policy_id = settings.retention_policy_id or ""

    def to_domain(self) -> EventProfile:
        return EventProfile(
            id=self.id,
            settings=ProfileSettings(
                name=self.name,
                title=self.title,
                subtitle=self.subtitle,
                start_button_text=self.start_button_text,
                logo_asset_id=self.logo_asset_id,
                background_asset_id=self.background_asset_id,
                theme=_theme_of(self.theme),
                enabled_layouts=tuple(row.template_key for row in self.layouts),
                allow_surprise_me=self.allow_surprise_me,
                countdown_seconds=self.countdown_seconds,
                mirror=self.mirror,
                inactivity_timeout_s=self.inactivity_timeout_s,
                retake_mode=RetakeMode(self.retake_mode),
                retakes_per_photo=self.retakes_per_photo,
                retake_limit=RetakeLimit(self.retake_limit),
                shot_advance=ShotAdvance(self.shot_advance),
                decorate_seconds=self.decorate_seconds,
                hidden_frames=tuple(str(f) for f in json.loads(self.hidden_frames or "[]")),
                footer_mode=FooterMode(self.footer_mode),
                footer_text=self.footer_text,
                footer_logo_asset_id=self.footer_logo_asset_id,
                footer_height_pct=self.footer_height_pct,
                delivery_mode=DeliveryMode(self.delivery_mode),
                retention_policy_id=self.retention_policy_id or None,
            ),
            is_active=self.is_active,
            revision=self.revision,
            created_at=self.created_at,
            updated_at=self.updated_at,
            deleted_at=self.deleted_at,
        )


def _theme_json(theme: EventTheme) -> str:
    return json.dumps(
        {
            "tokens": dict(theme.tokens),
            "source": theme.source.value,
            "preset": theme.preset,
            "palette": list(theme.palette),
            "text_outline": theme.text_outline,
            "countdown_colour": theme.countdown_colour,
            "countdown_outline": theme.countdown_outline,
        },
        sort_keys=True,
    )


def _theme_of(raw: str) -> EventTheme:
    data = json.loads(raw)
    return EventTheme(
        tokens={str(k): str(v) for k, v in data["tokens"].items()},
        source=ThemeSource(data.get("source", ThemeSource.CUSTOM.value)),
        preset=data.get("preset"),
        palette=tuple(str(c) for c in data.get("palette", [])),
        text_outline=data.get("text_outline"),
        countdown_colour=data.get("countdown_colour"),
        countdown_outline=data.get("countdown_outline"),
    )


def _rowcount(result: Result[Any]) -> int:
    return cast(CursorResult[Any], result).rowcount


def _layout_rows(profile_id: str, settings: ProfileSettings) -> list[EventProfileLayoutRow]:
    return [
        EventProfileLayoutRow(profile_id=profile_id, template_key=key, position=index)
        for index, key in enumerate(settings.enabled_layouts)
    ]


def _usage_name(row: EventProfileRow) -> str:
    return row.name if row.deleted_at is None else f"{row.name} (deleted)"


def _conflict(exc: IntegrityError) -> ProfileConflictError:
    message = str(exc.orig)
    if "name_key" in message:
        return ProfileConflictError("another live profile already uses this name")
    if "FOREIGN KEY" in message:
        return ProfileConflictError("a referenced asset does not exist")
    return ProfileConflictError("the change conflicts with the stored profiles")


class SqlEventProfileRepository(EventProfileRepository):
    def __init__(self, engine: Engine) -> None:
        self._sessions = sessionmaker(bind=engine, expire_on_commit=False)

    def list_profiles(self, include_deleted: bool) -> list[EventProfile]:
        query = select(EventProfileRow).order_by(EventProfileRow.created_at, EventProfileRow.id)
        if not include_deleted:
            query = query.where(EventProfileRow.deleted_at.is_(None))
        with self._sessions() as session:
            return [row.to_domain() for row in session.scalars(query)]

    def get(self, profile_id: str) -> EventProfile | None:
        with self._sessions() as session:
            row = session.get(EventProfileRow, profile_id)
            return None if row is None else row.to_domain()

    def get_active(self) -> EventProfile | None:
        with self._sessions() as session:
            row = session.scalars(
                select(EventProfileRow).where(EventProfileRow.is_active.is_(True))
            ).first()
            return None if row is None else row.to_domain()

    def add(self, profile: EventProfile) -> EventProfile:
        row = EventProfileRow(
            id=profile.id,
            is_active=False,
            revision=profile.revision,
            created_at=profile.created_at,
            updated_at=profile.updated_at,
            deleted_at=None,
        )
        row.apply(profile.settings)
        row.layouts = _layout_rows(profile.id, profile.settings)
        try:
            with self._sessions.begin() as session:
                session.add(row)
        except IntegrityError as exc:
            raise _conflict(exc) from exc
        return self._require(profile.id)

    def update(
        self, profile_id: str, settings: ProfileSettings, expected_revision: int, at: datetime
    ) -> EventProfile:
        try:
            with self._sessions.begin() as session:
                # Write first: the conditional UPDATE takes SQLite's write lock at once, so a
                # concurrent writer can never interleave between the revision check and the change.
                changed = _rowcount(
                    session.execute(
                        update(EventProfileRow)
                        .where(
                            EventProfileRow.id == profile_id,
                            EventProfileRow.revision == expected_revision,
                            EventProfileRow.deleted_at.is_(None),
                        )
                        .values(revision=EventProfileRow.revision + 1, updated_at=at)
                        .execution_options(synchronize_session=False)
                    )
                )
                if changed != 1:
                    self._explain_miss(session, profile_id, expected_revision)
                row = session.get(EventProfileRow, profile_id, populate_existing=True)
                assert row is not None
                if row.is_active and not settings.enabled_layouts:
                    # Checked under the write lock, so no concurrent activation slips past it.
                    raise ProfileValidationError([NO_SIZES_FOR_ACTIVE])
                row.apply(settings)
                # The whole list (membership and order) is replaced in this one transaction.
                session.execute(
                    delete(EventProfileLayoutRow).where(
                        EventProfileLayoutRow.profile_id == profile_id
                    )
                )
                session.expire(row, ["layouts"])
                session.flush()
                if settings.enabled_layouts:
                    session.execute(
                        insert(EventProfileLayoutRow),
                        [
                            {"profile_id": profile_id, "template_key": key, "position": index}
                            for index, key in enumerate(settings.enabled_layouts)
                        ],
                    )
        except IntegrityError as exc:
            raise _conflict(exc) from exc
        return self._require(profile_id)

    def activate(self, profile_id: str, at: datetime) -> EventProfile:
        with self._sessions.begin() as session:
            # One transaction: clear the previous active profile, then activate the target. The
            # partial unique index guarantees a single active row even under concurrent callers.
            session.execute(
                update(EventProfileRow)
                .where(EventProfileRow.is_active.is_(True), EventProfileRow.id != profile_id)
                .values(is_active=False, updated_at=at)
                .execution_options(synchronize_session=False)
            )
            has_sizes = (
                select(EventProfileLayoutRow.template_key)
                .where(EventProfileLayoutRow.profile_id == profile_id)
                .exists()
            )
            changed = _rowcount(
                session.execute(
                    update(EventProfileRow)
                    .where(
                        EventProfileRow.id == profile_id,
                        EventProfileRow.deleted_at.is_(None),
                        has_sizes,
                    )
                    .values(is_active=True, updated_at=at)
                    .execution_options(synchronize_session=False)
                )
            )
            if changed != 1:
                existing = session.get(EventProfileRow, profile_id)
                if existing is None:
                    raise ProfileNotFoundError(profile_id)
                if existing.deleted_at is not None:
                    raise ProfileConflictError(
                        "a deleted profile can not be activated; restore it first"
                    )
                raise ProfileConflictError(NO_SIZES_FOR_ACTIVE)
        return self._require(profile_id)

    def soft_delete(self, profile_id: str, expected_revision: int, at: datetime) -> EventProfile:
        with self._sessions.begin() as session:
            changed = _rowcount(
                session.execute(
                    update(EventProfileRow)
                    .where(
                        EventProfileRow.id == profile_id,
                        EventProfileRow.revision == expected_revision,
                        EventProfileRow.deleted_at.is_(None),
                        EventProfileRow.is_active.is_(False),
                    )
                    .values(deleted_at=at, updated_at=at, revision=EventProfileRow.revision + 1)
                    .execution_options(synchronize_session=False)
                )
            )
            if changed != 1:
                existing = session.get(EventProfileRow, profile_id)
                if existing is not None and existing.deleted_at is None and existing.is_active:
                    raise ProfileConflictError(
                        "the active profile can not be deleted; activate another profile first"
                    )
                self._explain_miss(session, profile_id, expected_revision)
        return self._require(profile_id)

    def remove_deleted(self, profile_id: str) -> bool:
        with self._sessions.begin() as session:
            return bool(
                _rowcount(
                    session.execute(
                        delete(EventProfileRow)
                        .where(
                            EventProfileRow.id == profile_id,
                            EventProfileRow.deleted_at.is_not(None),
                            EventProfileRow.is_active.is_(False),
                        )
                        .execution_options(synchronize_session=False)
                    )
                )
            )

    def restore(self, profile_id: str, at: datetime) -> EventProfile:
        try:
            with self._sessions.begin() as session:
                changed = _rowcount(
                    session.execute(
                        update(EventProfileRow)
                        .where(
                            EventProfileRow.id == profile_id,
                            EventProfileRow.deleted_at.is_not(None),
                        )
                        .values(
                            deleted_at=None, updated_at=at, revision=EventProfileRow.revision + 1
                        )
                        .execution_options(synchronize_session=False)
                    )
                )
                if changed != 1:
                    if session.get(EventProfileRow, profile_id) is None:
                        raise ProfileNotFoundError(profile_id)
                    raise ProfileConflictError("the profile is not deleted")
        except IntegrityError as exc:
            raise _conflict(exc) from exc
        return self._require(profile_id)

    def count_using_policy(self, policy_id: str) -> int:
        with self._sessions() as session:
            return int(
                session.scalar(
                    select(func.count())
                    .select_from(EventProfileRow)
                    .where(EventProfileRow.retention_policy_id == policy_id)
                )
                or 0
            )

    def names_by_layout(self) -> dict[str, list[str]]:
        with self._sessions() as session:
            pairs = session.execute(
                select(EventProfileLayoutRow.template_key, EventProfileRow)
                .join(EventProfileRow, EventProfileRow.id == EventProfileLayoutRow.profile_id)
                .order_by(EventProfileRow.name)
            )
            usage: dict[str, list[str]] = {}
            for template_key, row in pairs:
                usage.setdefault(template_key, []).append(_usage_name(row))
            return usage

    def _require(self, profile_id: str) -> EventProfile:
        profile = self.get(profile_id)
        if profile is None:  # pragma: no cover - rows are never hard-deleted
            raise ProfileNotFoundError(profile_id)
        return profile

    @staticmethod
    def _explain_miss(session: Session, profile_id: str, expected_revision: int) -> None:
        existing = session.get(EventProfileRow, profile_id)
        if existing is None:
            raise ProfileNotFoundError(profile_id)
        if existing.deleted_at is not None:
            raise ProfileConflictError("the profile is deleted; restore it first")
        raise ProfileConflictError(
            f"the profile was changed elsewhere (revision {existing.revision}, "
            f"expected {expected_revision}); reload and try again"
        )
