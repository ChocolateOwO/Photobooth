"""Runs the same Drive sign-in as CONNECT-GOOGLE-DRIVE.cmd, started from the admin page.

The browser sign-in opens on the booth itself and can take minutes, so it runs on a thread and
the page asks for the status. Delivery reads google-drive.json for every visit, so a finished
connection is used without a restart.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from photobooth.modules.delivery.drive import (
    DRIVE_CONFIG_NAME,
    EVENT_FOLDERS_NAME,
    DriveError,
    GoogleDrive,
    drive_id,
    event_folders,
    read_json,
    save_json,
)
from photobooth.modules.delivery.drive_oauth import client_credentials, connect_drive, folder_target
from photobooth.modules.delivery.drive_setup_domain import (
    DriveSetup,
    DriveSetupBusyError,
    DriveSetupRefusedError,
    DriveSetupStatus,
)

CLIENT_FILE_NAME = "google-drive-client.json"
_LINK_WAIT = 5.0
_FOLDER_URL = "https://drive.google.com/drive/folders/"


def _same_account(credentials: dict[str, Any], main_root: str) -> None:
    GoogleDrive(credentials).check_root(main_root)


class LocalDriveSetup(DriveSetup):
    def __init__(
        self,
        config_dir: Path,
        connect: Callable[..., str] = connect_drive,
        same_account: Callable[[dict[str, Any], str], None] = _same_account,
    ) -> None:
        self._client = config_dir / CLIENT_FILE_NAME
        self._config = config_dir / DRIVE_CONFIG_NAME
        self._events = config_dir / EVENT_FOLDERS_NAME
        self._same_account = same_account
        self._connect = connect
        self._lock = threading.Lock()
        self._waiting = False
        self._login_url: str | None = None
        self._error: str | None = None

    def status(self) -> DriveSetupStatus:
        connected = self._config.is_file()
        folder_url = None
        if connected:
            try:
                root = drive_id(read_json(self._config).get("root_id"))
                folder_url = _FOLDER_URL + root
            except DriveError:
                connected = False
        try:
            events = {key: _FOLDER_URL + root for key, root in event_folders(self._events).items()}
        except DriveError:
            events = {}
        if self._waiting:
            state = "waiting"
        elif self._error:
            state = "failed"
        else:
            state = "connected" if connected else "off"
        return DriveSetupStatus(
            state=state,
            connected=connected,
            client_saved=self._client.is_file(),
            login_url=self._login_url if self._waiting else None,
            folder_url=folder_url,
            error=self._error,
            event_folders=events,
        )

    def connect(self, client_json: str, folder_url: str) -> DriveSetupStatus:
        folder = folder_url.strip()

        def prepare() -> None:
            self._prepare(client_json.strip().lstrip("\ufeff"), folder)

        def sign_in(opened: Callable[[str], None]) -> None:
            self._connect(self._client, self._config, folder, on_link=opened)

        return self._start(prepare, sign_in)

    def disconnect(self) -> DriveSetupStatus:
        """Forget the account and the event folders; the key file stays for the next sign-in."""
        with self._lock:
            if self._waiting:
                raise DriveSetupBusyError()
            self._config.unlink(missing_ok=True)
            self._events.unlink(missing_ok=True)
            self._error = None
        return self.status()

    def set_event_folder(self, event_id: str, folder_url: str) -> DriveSetupStatus:
        folder = folder_url.strip()
        if not folder:
            with self._lock:
                self._save_event(event_id, None)
            return self.status()

        def prepare() -> None:
            if not self._config.is_file():
                raise DriveSetupRefusedError("Connect Google Drive first")
            try:
                folder_target(folder)
            except DriveError as exc:
                raise DriveSetupRefusedError(str(exc)) from exc

        # Google only lets the booth use a folder the organizer picks, so each new folder
        # needs one visit to Google. It is signed in aside and kept only for the same account.
        def sign_in(opened: Callable[[str], None]) -> None:
            aside = self._config.with_name("google-drive-picking.json")
            try:
                self._connect(self._client, aside, folder, on_link=opened)
                picked = read_json(aside)
                main_root = drive_id(read_json(self._config).get("root_id"))
                try:
                    self._same_account(picked, main_root)
                except DriveError as exc:
                    raise DriveError("Choose the same Google account the booth uses") from exc
                save_json(self._config, {**picked, "root_id": main_root})
                self._save_event(event_id, drive_id(picked.get("root_id")))
            finally:
                aside.unlink(missing_ok=True)

        return self._start(prepare, sign_in)

    def _save_event(self, event_id: str, root: str | None) -> None:
        folders = event_folders(self._events)
        if root is None:
            folders.pop(event_id, None)
        else:
            folders[event_id] = root
        save_json(self._events, dict(folders))

    def _start(
        self,
        prepare: Callable[[], None],
        sign_in: Callable[[Callable[[str], None]], None],
    ) -> DriveSetupStatus:
        with self._lock:
            if self._waiting:
                raise DriveSetupBusyError()
            prepare()
            self._waiting, self._login_url, self._error = True, None, None
        ready = threading.Event()
        threading.Thread(target=self._run, args=(sign_in, ready), daemon=True).start()
        ready.wait(_LINK_WAIT)
        return self.status()

    def _prepare(self, client_json: str, folder_url: str) -> None:
        """Check everything that can be checked before Google is opened, then keep the key."""
        try:
            folder_target(folder_url)
            if not client_json:
                if not self._client.is_file():
                    raise DriveSetupRefusedError("Choose the key file downloaded from Google first")
                client_credentials(read_json(self._client))
                return
            try:
                client = json.loads(client_json)
            except ValueError:
                client = None
            if not isinstance(client, dict):
                raise DriveSetupRefusedError("This is not the key file: it is not valid JSON")
            client_credentials(client)
            save_json(self._client, client)
        except DriveError as exc:
            raise DriveSetupRefusedError(str(exc)) from exc

    def _run(
        self, sign_in: Callable[[Callable[[str], None]], None], ready: threading.Event
    ) -> None:
        def opened(url: str) -> None:
            self._login_url = url
            ready.set()

        error: str | None = None
        try:
            sign_in(opened)
        except DriveError as exc:
            error = str(exc)
        except Exception:
            logging.getLogger(__name__).exception("Drive sign-in failed")
            error = "Google sign-in could not finish. Try again."
        finally:
            self._error = error
            self._waiting = False
            ready.set()
