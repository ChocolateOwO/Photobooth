"""Connecting Google Drive from the admin page: what the routes need, free of infrastructure."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DriveSetupStatus:
    state: str  # "off" | "waiting" | "connected" | "failed"
    connected: bool
    client_saved: bool
    login_url: str | None = None
    folder_url: str | None = None
    error: str | None = None
    event_folders: dict[str, str] = field(default_factory=dict)


class DriveSetupRefusedError(Exception):
    """The key file or folder link can not be used; the message is safe to show."""


class DriveSetupBusyError(Exception):
    def __init__(self) -> None:
        super().__init__("A Google sign-in is already waiting. Finish it first.")


class DriveSetup:
    """Port implemented in drive_setup; a plain class so the composition root registers it."""

    def status(self) -> DriveSetupStatus:
        raise NotImplementedError

    def connect(self, client_json: str, folder_url: str) -> DriveSetupStatus:
        raise NotImplementedError

    def disconnect(self) -> DriveSetupStatus:
        raise NotImplementedError

    def set_event_folder(self, event_id: str, folder_url: str) -> DriveSetupStatus:
        """An empty link goes back to the booth's main folder."""
        raise NotImplementedError
