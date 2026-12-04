"""Google Drive delivery for the finished photos of an individual visit."""

from __future__ import annotations

import json
import re
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from photobooth.core.errors import PhotoboothError
from photobooth.modules.delivery.domain import DeliveryUnavailableError

DRIVE_CONFIG_NAME = "google-drive.json"
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.file"
_API = "https://www.googleapis.com/drive/v3/"
_UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
_OAUTH_ENDPOINT = "https://oauth2.googleapis.com/token"
_FOLDER = "application/vnd.google-apps.folder"
_DRIVE_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")


class DriveError(PhotoboothError):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class ExportFile:
    key: str
    name: str
    mime: str


class VisitExports(Protocol):
    def plan(self, session_id: str) -> tuple[datetime, list[ExportFile]]: ...

    def read(self, session_id: str, key: str) -> bytes: ...


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise DriveError(f"Could not read {path.name}") from exc
    if not isinstance(value, dict):
        raise DriveError(f"Invalid JSON object in {path.name}")
    return value


def save_json(path: Path, value: dict[str, Any]) -> None:
    """Publish complete records, including the IDs needed to retry after an interruption."""
    temp: Path | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as out:
            temp = Path(out.name)
            json.dump(value, out)
        temp.replace(path)
    except OSError as exc:
        raise DriveError(f"Could not save {path.name}") from exc
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def drive_id(value: object) -> str:
    if not isinstance(value, str) or not _DRIVE_ID.fullmatch(value):
        raise DriveError("Google Drive returned an invalid file ID")
    return value


def _json_request(request: Request, operation: str) -> dict[str, Any]:
    try:
        # The callers construct HTTPS requests only to fixed Google API endpoints.
        with urlopen(request, timeout=12) as response:  # noqa: S310
            result = json.load(response)
    except HTTPError as exc:
        # Never include Google's response body or authorization headers in user-visible errors.
        raise DriveError(f"Google Drive: {operation} failed (HTTP {exc.code})", exc.code) from exc
    except (URLError, OSError, ValueError) as exc:
        raise DriveError(f"Google Drive: {operation} could not be completed") from exc
    if not isinstance(result, dict):
        raise DriveError(f"Google Drive: invalid response for {operation}")
    return result


def exchange_token(parameters: dict[str, str]) -> dict[str, Any]:
    request = Request(
        _OAUTH_ENDPOINT,
        data=urlencode(parameters).encode("ascii"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    return _json_request(request, "authorization")


class GoogleDrive:
    def __init__(self, credentials: dict[str, Any]) -> None:
        self._credentials = credentials
        self._token = ""
        self._expires = 0.0

    def _access_token(self) -> str:
        if time.monotonic() >= self._expires:
            keys = ("client_id", "client_secret", "refresh_token")
            if not all(isinstance(self._credentials.get(key), str) for key in keys):
                raise DriveError("Google Drive credentials are incomplete; reconnect Drive")
            result = exchange_token(
                {
                    **{key: self._credentials[key] for key in keys},
                    "grant_type": "refresh_token",
                }
            )
            token, seconds = result.get("access_token"), result.get("expires_in")
            if not isinstance(token, str) or not isinstance(seconds, int) or seconds <= 0:
                raise DriveError("Google Drive did not return an access token")
            self._token = token
            self._expires = time.monotonic() + max(1, seconds - 60)
        return self._token

    def _request(
        self,
        url: str,
        *,
        operation: str,
        body: bytes | None = None,
        content_type: str = "application/json",
    ) -> dict[str, Any]:
        if not (url.startswith(_API) or url.startswith(_UPLOAD + "?")):
            raise DriveError("Invalid Google Drive endpoint")
        return _json_request(
            Request(  # noqa: S310 - the endpoint is restricted above
                url,
                data=body,
                headers={
                    "Authorization": f"Bearer {self._access_token()}",
                    "Content-Type": content_type,
                },
            ),
            operation,
        )

    def allocate(self, count: int) -> list[str]:
        ids = self._request(
            f"{_API}files/generateIds?space=drive&count={count}", operation="allocate file IDs"
        ).get("ids")
        if not isinstance(ids, list) or len(ids) != count:
            raise DriveError("Google Drive did not allocate enough file IDs")
        return [drive_id(value) for value in ids]

    def _create(self, url: str, body: bytes, content_type: str) -> None:
        try:
            self._request(url, operation="save file", body=body, content_type=content_type)
        except DriveError as exc:
            # An upload retried with its preallocated ID may already have succeeded.
            if exc.status != 409:
                raise

    def folder(self, file_id: str, name: str, parent: str | None = None) -> None:
        metadata: dict[str, Any] = {"id": file_id, "name": name, "mimeType": _FOLDER}
        if parent is not None:
            metadata["parents"] = [parent]
        self._create(
            f"{_API}files?fields=id&ignoreDefaultVisibility=true",
            json.dumps(metadata).encode(),
            "application/json",
        )

    def check_root(self, file_id: str) -> None:
        result = self._request(
            f"{_API}files/{drive_id(file_id)}?fields=mimeType,trashed,shared",
            operation="check the existing studio folder",
        )
        if result.get("mimeType") != _FOLDER or result.get("trashed") is not False:
            raise DriveError("Restore the APOE Photobooth folder in Google Drive and try again")
        if result.get("shared") is not False:
            raise DriveError("Make the main APOE Photobooth folder private before uploading")

    def upload(self, file_id: str, parent: str, file: ExportFile, data: bytes) -> None:
        boundary = uuid.uuid4().hex
        metadata = {"id": file_id, "parents": [parent], "name": file.name, "mimeType": file.mime}
        body = b"".join(
            [
                f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode(),
                json.dumps(metadata).encode(),
                f"\r\n--{boundary}\r\nContent-Type: {file.mime}\r\n\r\n".encode(),
                data,
                f"\r\n--{boundary}--\r\n".encode(),
            ]
        )
        self._create(
            f"{_UPLOAD}?uploadType=multipart&fields=id&ignoreDefaultVisibility=true",
            body,
            f"multipart/related; boundary={boundary}",
        )

    def resource_key(self, folder: str) -> str | None:
        value = self._request(
            f"{_API}files/{drive_id(folder)}?fields=resourceKey", operation="get folder link"
        ).get("resourceKey")
        return drive_id(value) if value else None

    def share_visit(self, folder: str) -> None:
        permissions = f"{_API}files/{drive_id(folder)}/permissions"
        existing = self._request(
            f"{permissions}?fields=permissions(type,role,allowFileDiscovery)",
            operation="check folder sharing",
        )
        if any(
            rule.get("type") == "anyone"
            and rule.get("role") == "reader"
            and rule.get("allowFileDiscovery") is False
            for rule in existing.get("permissions", [])
        ):
            return
        self._request(
            f"{permissions}?fields=id",
            operation="share this visit",
            body=json.dumps(
                {
                    "type": "anyone",
                    "role": "reader",
                    "allowFileDiscovery": False,
                }
            ).encode(),
        )


EVENT_FOLDERS_NAME = "google-drive-events.json"


def event_folders(path: Path) -> dict[str, str]:
    """The Drive folder chosen for each event (profile ID to folder ID); empty when none."""
    if not path.is_file():
        return {}
    return {str(key): drive_id(value) for key, value in read_json(path).items()}


class DriveDelivery:
    def __init__(
        self,
        config: Path,
        records: Path,
        outputs: VisitExports,
        event_of: Callable[[str], str | None] | None = None,
    ) -> None:
        self.config = config
        self._event_of = event_of
        self._records = records
        self._outputs = outputs

    def export(self, session_id: str) -> tuple[str, bool]:
        """Run under the visit lock; a retry uses the same folder and file IDs."""
        finished, files = self._outputs.plan(session_id)
        if not files:
            raise DeliveryUnavailableError("this visit has no finished photos")
        credentials = read_json(self.config)
        root = drive_id(credentials.get("root_id"))
        if self._event_of and (event := self._event_of(session_id)):
            root = event_folders(self.config.with_name(EVENT_FOLDERS_NAME)).get(event, root)
        outputs = [file.key for file in files]
        record_path = self._records / f"{uuid.UUID(session_id)}.json"
        drive = GoogleDrive(credentials)
        if record_path.exists():
            record = read_json(record_path)
        else:
            folder, *allocated = drive.allocate(len(files) + 1)
            record = {"root": root, "folder": folder, "photos": allocated, "outputs": outputs}
            save_json(record_path, record)
        # A visit already started stays in its folder when the event's folder is changed later.
        root = drive_id(record.get("root"))
        if record.get("outputs") != outputs:
            raise DriveError("The saved Drive export does not match this finished visit")
        folder = drive_id(record.get("folder"))
        published_now = record.get("published") is not True
        if published_now:
            drive.check_root(root)
            photos = record.get("photos")
            if not isinstance(photos, list) or len(photos) != len(files):
                raise DriveError("The saved Drive export is incomplete")
            timestamp = finished.astimezone().strftime("%Y-%m-%d %H%M%S")
            drive.folder(folder, f"{timestamp} - {session_id[:8]}", root)
            for remote_id, file in zip(photos, files, strict=True):
                drive.upload(
                    drive_id(remote_id), folder, file, self._outputs.read(session_id, file.key)
                )
            drive.share_visit(folder)
            record["resource_key"] = drive.resource_key(folder)
            record["published"] = True
            save_json(record_path, record)
        link = f"https://drive.google.com/drive/folders/{folder}"
        if key := record.get("resource_key"):
            link += f"?resourcekey={drive_id(key)}"
        return link, published_now
