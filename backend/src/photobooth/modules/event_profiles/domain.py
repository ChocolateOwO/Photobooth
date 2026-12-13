"""Event Profile domain: validated settings, entity, repository port and lookup ports."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from photobooth.modules.themes.domain import EventTheme, default_theme

COUNTDOWN_SECONDS = 5  # default for new profiles
COUNTDOWN_MIN_S = 1
COUNTDOWN_MAX_S = 10
NAME_MAX_LENGTH = 80
INACTIVITY_MIN_S = 30
INACTIVITY_MAX_S = 900
# Time a guest has to decorate the finished photos before the booth moves on by itself.
DECORATE_SECONDS = 300
DECORATE_MIN_S = 30
DECORATE_MAX_S = 900
# How many times one photo may be taken again (the visit's own cap is this plus the first try).
RETAKES_PER_PHOTO = 2
RETAKES_MIN = 1
RETAKES_MAX = 10
# The client's mark in the band at the bottom of the booth screens (the space under the raised
# controls): its words, its own picture, or nothing. Its height is a share of the screen height.
FOOTER_TEXT = "a Place on earth ."
FOOTER_TEXT_MAX = 60
FOOTER_HEIGHT_PCT = 10
FOOTER_HEIGHT_MIN = 4
FOOTER_HEIGHT_MAX = 16
MAX_LAYOUTS = 24
NO_SIZES_FOR_ACTIVE = (
    "No photo sizes are available to participants. Choose at least one photo size before this "
    "profile can be the active event."
)
NO_FRAMES_FOR_ACTIVE = (
    "No frames exist for the chosen photo sizes. Choose another photo size or add a frame "
    "before this profile can be the active event."
)


class RetakeMode(StrEnum):
    NONE = "none"
    PER_PHOTO = "per_photo"
    ALL = "all"


class FooterMode(StrEnum):
    TEXT = "text"
    IMAGE = "image"
    NONE = "none"


class RetakeLimit(StrEnum):
    """What the retake number counts."""

    PER_PHOTO = "per_photo"  # each photo may be taken again that many times
    TOTAL = "total"  # that many retakes for the whole visit, shared by its photos


class ShotAdvance(StrEnum):
    """How the next photo of a session starts."""

    AUTO = "auto"  # its countdown starts by itself
    TAP = "tap"  # the guest presses Start before each photo
    FIRST = "first"  # the guest presses Start once; the other photos start by themselves


class DeliveryMode(StrEnum):
    LOCAL_LINK = "local_link"  # confirmed: LAN-only QR delivery in the MVP


class ProfileError(Exception):
    """Base error for Event Profile operations."""


class ProfileValidationError(ProfileError):
    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = list(problems)


class ProfileNotFoundError(ProfileError):
    def __init__(self, profile_id: str) -> None:
        super().__init__(f"event profile not found: {profile_id}")


class ProfileConflictError(ProfileError):
    """Stale revision, duplicate name, or an operation not allowed in the current state."""


@dataclass(frozen=True)
class ProfileSettings:
    name: str
    title: str
    subtitle: str = ""
    start_button_text: str = "Start"
    logo_asset_id: str | None = None
    background_asset_id: str | None = None
    # Complete semantic colour set for every event-facing element (see themes.domain).
    theme: EventTheme = field(default_factory=default_theme)
    # Photo sizes (layout keys) participants may use. Every valid frame of these layouts is
    # offered at the booth, including frames uploaded later; the participant's chosen frame
    # decides the capture count and the outputs.
    enabled_layouts: tuple[str, ...] = field(default=())
    # Offer a "Surprise me" card (random choice among the offered frames; needs two or more).
    allow_surprise_me: bool = False
    countdown_seconds: int = COUNTDOWN_SECONDS
    mirror: bool = True
    inactivity_timeout_s: int = 120
    retake_mode: RetakeMode = RetakeMode.PER_PHOTO
    retakes_per_photo: int = RETAKES_PER_PHOTO
    retake_limit: RetakeLimit = RetakeLimit.PER_PHOTO
    shot_advance: ShotAdvance = ShotAdvance.FIRST
    decorate_seconds: int = DECORATE_SECONDS
    # Frames of the chosen photo sizes that this event does not show (kept for other events).
    hidden_frames: tuple[str, ...] = field(default=())
    footer_mode: FooterMode = FooterMode.TEXT
    footer_text: str = FOOTER_TEXT
    footer_logo_asset_id: str | None = None
    footer_height_pct: int = FOOTER_HEIGHT_PCT
    delivery_mode: DeliveryMode = DeliveryMode.LOCAL_LINK
    # The retention policy the event's visits keep (frozen in each visit when it starts). None
    # in a request: a new profile takes the booth's default policy, an edit keeps its own.
    retention_policy_id: str | None = None

    @property
    def name_key(self) -> str:
        """Case-insensitive uniqueness key."""
        return " ".join(self.name.split()).casefold()

    def problems(self) -> list[str]:
        found: list[str] = []
        for label, value, low, high in (
            ("name", self.name, 1, NAME_MAX_LENGTH),
            ("title", self.title, 1, 120),
            ("subtitle", self.subtitle, 0, 240),
            ("start_button_text", self.start_button_text, 1, 40),
        ):
            stripped = value.strip()
            if not low <= len(stripped) <= high:
                found.append(f"{label} must be {low}-{high} characters")
            if any(ord(ch) < 32 for ch in value):
                found.append(f"{label} must not contain control characters")
        found.extend(self.theme.problems())
        if len(set(self.enabled_layouts)) != len(self.enabled_layouts):
            found.append("a photo size can be chosen only once")
        if len(self.enabled_layouts) > MAX_LAYOUTS:
            found.append(f"at most {MAX_LAYOUTS} photo sizes can be chosen")
        countdown = self.countdown_seconds
        if (
            isinstance(countdown, bool)
            or not isinstance(countdown, int)
            or not COUNTDOWN_MIN_S <= countdown <= COUNTDOWN_MAX_S
        ):
            found.append(
                f"countdown_seconds must be a whole number from {COUNTDOWN_MIN_S} to "
                f"{COUNTDOWN_MAX_S}"
            )
        if not DECORATE_MIN_S <= self.decorate_seconds <= DECORATE_MAX_S:
            found.append(f"decorate_seconds must be {DECORATE_MIN_S}-{DECORATE_MAX_S} seconds")
        if not RETAKES_MIN <= self.retakes_per_photo <= RETAKES_MAX:
            found.append(f"retakes_per_photo must be {RETAKES_MIN}-{RETAKES_MAX}")
        if len(set(self.hidden_frames)) != len(self.hidden_frames):
            found.append("a frame can be hidden only once")
        if len(self.footer_text) > FOOTER_TEXT_MAX:
            found.append(f"footer_text must be at most {FOOTER_TEXT_MAX} characters")
        if not FOOTER_HEIGHT_MIN <= self.footer_height_pct <= FOOTER_HEIGHT_MAX:
            found.append(f"footer_height_pct must be {FOOTER_HEIGHT_MIN}-{FOOTER_HEIGHT_MAX}")
        if self.footer_mode == FooterMode.IMAGE and self.footer_logo_asset_id is None:
            found.append("the bottom logo needs a picture (or choose words or nothing)")
        if not INACTIVITY_MIN_S <= self.inactivity_timeout_s <= INACTIVITY_MAX_S:
            found.append(
                f"inactivity_timeout_s must be {INACTIVITY_MIN_S}-{INACTIVITY_MAX_S} seconds"
            )
        return found


@dataclass(frozen=True)
class EventProfile:
    id: str
    settings: ProfileSettings
    is_active: bool
    revision: int
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None

    @property
    def deleted(self) -> bool:
        return self.deleted_at is not None


class EventProfileRepository(ABC):
    @abstractmethod
    def list_profiles(self, include_deleted: bool) -> list[EventProfile]: ...

    @abstractmethod
    def get(self, profile_id: str) -> EventProfile | None: ...

    @abstractmethod
    def get_active(self) -> EventProfile | None: ...

    @abstractmethod
    def add(self, profile: EventProfile) -> EventProfile:
        """Raise ProfileConflictError when the name is already used by a live profile."""

    @abstractmethod
    def update(
        self, profile_id: str, settings: ProfileSettings, expected_revision: int, at: datetime
    ) -> EventProfile:
        """Replace settings when `expected_revision` matches; bump revision."""

    @abstractmethod
    def activate(self, profile_id: str, at: datetime) -> EventProfile:
        """Atomically make this live profile the only active one."""

    @abstractmethod
    def soft_delete(
        self, profile_id: str, expected_revision: int, at: datetime
    ) -> EventProfile: ...

    @abstractmethod
    def restore(self, profile_id: str, at: datetime) -> EventProfile: ...

    @abstractmethod
    def remove_deleted(self, profile_id: str) -> bool:
        """Delete a profile that is already deleted (soft) for good; False when it is not one.
        Its visits must be gone first (the database refuses otherwise)."""

    @abstractmethod
    def names_by_layout(self) -> dict[str, list[str]]:
        """layout key -> names of the profiles offering it (soft-deleted ones marked)."""

    @abstractmethod
    def count_using_policy(self, policy_id: str) -> int:
        """Profiles selecting this retention policy, soft-deleted ones included."""


class AssetLookup(Protocol):
    def exists(self, asset_id: str, kind: str) -> bool: ...


class FrameLookup(Protocol):
    """How many valid frames exist for these layouts (frames module)."""

    def valid_frame_count(self, layouts: Sequence[str], hidden: Sequence[str] = ()) -> int: ...


class RetentionChoices(Protocol):
    """The retention policies an Event Profile can select (the retention module)."""

    def exists(self, policy_id: str) -> bool: ...

    def default_id(self) -> str: ...


class HasKey(Protocol):
    @property
    def key(self) -> str: ...


class TemplateCatalog(Protocol):
    def list_latest(self) -> Sequence[HasKey]: ...
