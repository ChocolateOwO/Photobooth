"""Connect the operator's Drive using a Desktop OAuth client and loopback PKCE flow."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
import webbrowser
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

from photobooth.modules.delivery.drive import (
    DRIVE_SCOPE,
    DriveError,
    GoogleDrive,
    drive_id,
    exchange_token,
    read_json,
    save_json,
)


def folder_target(folder_url: str) -> str:
    """The folder ID in a Drive folder link; "" when no link was given."""
    if not folder_url:
        return ""
    folder = urlsplit(folder_url)
    if (folder.scheme, folder.netloc) != ("https", "drive.google.com") or not (
        folder.path.startswith("/drive/folders/")
    ):
        raise DriveError("Use the Google Drive folder link")
    return drive_id(folder.path.removeprefix("/drive/folders/").rstrip("/"))


def client_credentials(client: dict[str, Any]) -> dict[str, str]:
    """The id and secret of a Desktop OAuth client JSON, refusing anything else."""
    installed = client.get("installed")
    if not isinstance(installed, dict):
        raise DriveError("Download an OAuth client JSON with application type Desktop app")
    credentials: dict[str, str] = {}
    for key in ("client_id", "client_secret"):
        value = installed.get(key)
        if not isinstance(value, str) or not value:
            raise DriveError("The Desktop OAuth client JSON is incomplete")
        credentials[key] = value
    return credentials


def connect_drive(
    client_file: Path,
    config_file: Path,
    folder_url: str = "",
    on_link: Callable[[str], None] | None = None,
) -> str:
    target = folder_target(folder_url)
    credentials = client_credentials(read_json(client_file))

    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
    state = secrets.token_urlsafe(32)
    result: dict[str, str] = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, _format: str, *args: object) -> None:
            # The URL contains a short-lived OAuth authorization code.
            return

        def do_GET(self) -> None:
            request = urlsplit(self.path)
            if request.path == "/connect":
                self.send_response(302)
                self.send_header("Location", authorize_url)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                return
            query = parse_qs(request.query)
            if request.path != "/callback" or not hmac.compare_digest(
                query.get("state", [""])[0].encode(), state.encode()
            ):
                self.send_error(400, "Invalid OAuth callback")
                return
            if code := query.get("code", [""])[0]:
                if target and query.get("picked_file_ids", [""])[0] != target:
                    result["error"] = "Select the configured destination folder in Google Picker"
                    message = "เลือกโฟลเดอร์ปลายทางเดิมใน Google Drive แล้วลองใหม่ที่ /connect"
                else:
                    result["code"] = code
                    message = "ได้รับการอนุญาตแล้ว กลับไปที่หน้าต่าง Photobooth ได้เลย"
            else:
                error = query.get("error", [""])[0]
                known = {
                    "access_denied",
                    "invalid_request",
                    "server_error",
                    "temporarily_unavailable",
                }
                reason = f" ({error})" if error in known else ""
                result["error"] = f"Google did not grant access{reason}"
                message = f"Google ยังไม่ได้ให้สิทธิ์{reason} เปิดลิงก์ /connect เพื่อลองอีกครั้ง"
            self.send_response(200 if "code" in result else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(message.encode("utf-8"))

        def setup(self) -> None:
            super().setup()
            self.connection.settimeout(5)

    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        redirect = f"http://127.0.0.1:{server.server_port}/callback"
        parameters = {
            "client_id": credentials["client_id"],
            "redirect_uri": redirect,
            "response_type": "code",
            "scope": DRIVE_SCOPE,
            "state": state,
            "code_challenge": challenge.rstrip(b"=").decode("ascii"),
            "code_challenge_method": "S256",
            "access_type": "offline",
            "prompt": "select_account consent",
        }
        if target:
            parameters.update(
                {
                    "trigger_onepick": "true",
                    "allow_folder_selection": "true",
                }
            )
        query = urlencode(parameters)
        authorize_url = f"https://accounts.google.com/o/oauth2/v2/auth?{query}"
        login_url = f"http://127.0.0.1:{server.server_port}/connect"
        print(f"Open this link to connect Google Drive: {login_url}", flush=True)
        if on_link:
            on_link(login_url)
        webbrowser.open(login_url)
        server.timeout = 1
        deadline = time.monotonic() + 300
        while "code" not in result and time.monotonic() < deadline:
            server.handle_request()
    if "code" not in result:
        raise DriveError(result.get("error", "Google sign-in timed out"))
    tokens = exchange_token(
        {
            **credentials,
            "grant_type": "authorization_code",
            "code": result["code"],
            "code_verifier": verifier,
            "redirect_uri": redirect,
        }
    )
    refresh = tokens.get("refresh_token")
    scope = tokens.get("scope")
    if (
        not isinstance(refresh, str)
        or not refresh
        or not isinstance(scope, str)
        or DRIVE_SCOPE not in scope.split()
    ):
        raise DriveError("Google did not grant offline Drive access; reconnect and approve Drive")
    credentials["refresh_token"] = refresh

    drive = GoogleDrive(credentials)
    if target:
        root = target
        drive.check_root(root)
    elif config_file.exists():
        root = drive_id(read_json(config_file).get("root_id"))
        drive.check_root(root)
    else:
        (root,) = drive.allocate(1)
        drive.folder(root, "APOE Photobooth")
    save_json(config_file, {**credentials, "root_id": root})
    return f"https://drive.google.com/drive/folders/{root}"
