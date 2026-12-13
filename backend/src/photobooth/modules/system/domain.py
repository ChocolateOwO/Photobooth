"""System domain: value objects and repository interface (no framework imports)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol


class ComponentState(StrEnum):
    OK = "ok"
    ERROR = "error"


@dataclass(frozen=True)
class HealthReport:
    instance: str
    database: ComponentState

    @property
    def status(self) -> ComponentState:
        return ComponentState.OK if self.database is ComponentState.OK else ComponentState.ERROR


@dataclass(frozen=True)
class VersionInfo:
    app_version: str
    api_version: int
    instance: str
    schema_revision: str | None
    git_commit: str | None


class AppMetaRepository(ABC):
    """Persistence port for the `app_meta` key/value table."""

    INSTANCE_KEY = "instance"

    @abstractmethod
    def get(self, key: str) -> str | None: ...

    @abstractmethod
    def set_if_absent(self, key: str, value: str) -> str:
        """Store `value` unless the key exists; return the stored value either way."""

    def put(self, key: str, value: str) -> None:
        """Store `value`, replacing any earlier one."""
        raise NotImplementedError

    @abstractmethod
    def ping(self) -> bool:
        """True when the database answers a trivial query."""

    @abstractmethod
    def schema_revision(self) -> str | None: ...

    def read_instance(self) -> str | None:
        return self.get(self.INSTANCE_KEY)


BRAND_NAME = "APOE"
BRAND_TAGLINE = "PHOTOBOOTH"
BRAND_TEXT_MAX = 40


@dataclass(frozen=True)
class Brand:
    """The studio's own name, shown on the start page and in Admin (not an event's branding)."""

    name: str = BRAND_NAME
    tagline: str = BRAND_TAGLINE

    def problems(self) -> list[str]:
        found = []
        if not self.name.strip():
            found.append("Enter the studio name.")
        if len(self.name) > BRAND_TEXT_MAX or len(self.tagline) > BRAND_TEXT_MAX:
            found.append(f"Keep the name and the second line to {BRAND_TEXT_MAX} characters.")
        return found


@dataclass(frozen=True)
class InstanceFacts:
    """What the composition root knows about the running booth, gathered when asked."""

    profile: str
    started_at: datetime
    storage_bytes: int
    disk_free_bytes: int
    disk_total_bytes: int
    kiosk_url: str
    delivery_url: str
    active_event: str | None
    visits_in_progress: int
    last_cleanup_at: datetime | None
    last_cleanup_errors: tuple[str, ...]


class InstanceFactsSource(Protocol):
    def facts(self) -> InstanceFacts: ...
