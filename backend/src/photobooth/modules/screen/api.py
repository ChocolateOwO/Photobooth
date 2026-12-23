"""TV screen routes.

- GET  /tv                                 a page on the TV: type the six-digit code from Admin
- GET  /tv/pair?code=123456                pair the TV: device cookie + redirect /#pair-key=...
- GET  /api/booth/camera/frame.jpg         newest picture of the chosen PC camera (paired booth)
- GET  /api/booth/camera/source            {"hub": true} if the chosen camera is a Hub camera
- GET  /api/admin/screen                   TV address and the chosen PC camera (admin)
- GET  /api/admin/screen/cameras           this PC's cameras (admin)
- PUT  /api/admin/screen/camera            choose the camera the TV booth photographs with (admin)
- GET  /api/admin/screen/cameras/{i}.jpg   a still from one camera, to tell them apart (admin)
- POST /api/admin/screen/tv-code           a new six-digit TV pairing code (admin)
"""

from __future__ import annotations

from html import escape
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

from photobooth.core.admin_gate import require_admin
from photobooth.core.kiosk_pairing import DEVICE_COOKIE_MAX_AGE_SECONDS
from photobooth.core.web import (
    DeviceCookieSettings,
    device_cookie_name,
    is_screen_request,
    provide,
    require_device,
)
from photobooth.modules.screen.domain import CameraUnavailableError, TvAddress
from photobooth.modules.screen.service import PcCameraService, TvPairingService

Cameras = Annotated[PcCameraService, Depends(provide(PcCameraService))]
Pairing = Annotated[TvPairingService, Depends(provide(TvPairingService))]
CookieSettings = Annotated[DeviceCookieSettings, Depends(provide(DeviceCookieSettings))]


Address = Annotated[TvAddress, Depends(provide(TvAddress))]

tv_router = APIRouter(tags=["screen"])
booth_camera_router = APIRouter(
    prefix="/api/booth/camera", tags=["screen"], dependencies=[Depends(require_device)]
)
admin_router = APIRouter(
    prefix="/api/admin/screen",
    tags=["admin-screen"],
    dependencies=[Depends(require_device), Depends(require_admin)],
)

_NO_STORE = {"Cache-Control": "no-store"}
# Sharp enough for a 4K TV's live picture, small enough for Wi-Fi at about ten pictures a second.
PREVIEW_WIDTH = 960


def _jpeg(data: bytes) -> Response:
    return Response(content=data, media_type="image/jpeg", headers=_NO_STORE)


def _tv_page(message: str = "") -> str:
    note = f'<p class="note">{escape(message)}</p>' if message else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Connect this device</title>
<style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#111;color:#f4f4f4;
font:24px/1.4 system-ui,sans-serif}}
form{{display:grid;gap:24px;text-align:center;padding:32px}}
input{{font-size:56px;letter-spacing:12px;text-align:center;width:8ch;padding:12px;
border:2px solid #666;border-radius:12px;background:#222;color:#fff}}
button{{font-size:32px;padding:16px 48px;border:0;border-radius:12px;background:#4f8cff;color:#fff}}
.note{{color:#ffb4a8}}
</style></head><body>
<form method="get" action="/tv/pair">
<h1>Connect this device to the photobooth</h1>
<p>In Admin on the booth PC, open Camera and guest devices and press "Show pairing code".</p>
{note}
<input name="code" inputmode="numeric" pattern="[0-9]{{6}}" maxlength="6" autocomplete="off"
 autofocus required aria-label="Six-digit code">
<button type="submit">Connect</button>
</form></body></html>"""


@tv_router.get("/tv", include_in_schema=False, response_model=None)
def tv_page(request: Request, pairing: Pairing, cookie: CookieSettings) -> Response:
    if getattr(request.state, "guest_access", False):
        if request.headers.get("sec-fetch-site") == "cross-site":
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "open the booth from the local Guest page"
            )
        # A browser can keep the HttpOnly cookie after clearing its UI storage.
        # Renew both parts at Guest entry so the menu and photo controls work together.
        return _screen_redirect(request, cookie, *pairing.open_guest_screen())
    return HTMLResponse(_tv_page(), headers=_NO_STORE)


@tv_router.get("/tv/pair", include_in_schema=False, response_model=None)
def tv_pair(
    request: Request,
    pairing: Pairing,
    cookie: CookieSettings,
    code: Annotated[str | None, Query(max_length=16)] = None,
) -> Response:
    issued = pairing.consume(code, screen=is_screen_request(request))
    if issued is None:
        return HTMLResponse(
            _tv_page("That code did not work. Show a new code in Admin and try again."),
            status_code=status.HTTP_403_FORBIDDEN,
            headers=_NO_STORE,
        )
    return _screen_redirect(request, cookie, *issued)


def _screen_redirect(
    request: Request,
    cookie: DeviceCookieSettings,
    credential: str,
    key: str,
) -> RedirectResponse:
    # As /kiosk/pair: the key travels only in the fragment, which browsers never send to servers.
    response = RedirectResponse(url=f"/booth#pair-key={key}", status_code=status.HTTP_303_SEE_OTHER)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.set_cookie(
        device_cookie_name(request, cookie),
        credential,
        httponly=True,
        samesite="strict",
        path="/",
        max_age=DEVICE_COOKIE_MAX_AGE_SECONDS,
    )
    return response


@booth_camera_router.get("/frame.jpg", response_class=Response)
def booth_frame(cameras: Cameras, preview: Annotated[bool, Query()] = False) -> Response:
    try:
        return _jpeg(cameras.frame(PREVIEW_WIDTH if preview else None))
    except CameraUnavailableError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "camera unavailable") from exc


class CameraSourceResponse(BaseModel):
    hub: bool
    capture_width: int


class PcCameraResponse(BaseModel):
    index: int
    label: str


class ScreenResponse(BaseModel):
    tv_url: str | None
    camera_index: int | None
    capture_width: int


class CameraChoice(BaseModel):
    index: int | None = Field(default=None, ge=0, le=899)
    capture_width: Literal[1920, 2048, 2560, 3840] | None = None


@booth_camera_router.get("/source", response_model=CameraSourceResponse)
def booth_source(cameras: Cameras, response: Response) -> CameraSourceResponse:
    response.headers["Cache-Control"] = "no-store"
    return CameraSourceResponse(hub=cameras.chosen_is_hub(), capture_width=cameras.capture_width())


class TvCodeResponse(BaseModel):
    code: str
    expires_in_seconds: int
    tv_url: str | None


@admin_router.get("", response_model=ScreenResponse)
def screen(cameras: Cameras, address: Address, response: Response) -> ScreenResponse:
    response.headers["Cache-Control"] = "no-store"
    return _screen_details(cameras, address)


@admin_router.get("/cameras", response_model=list[PcCameraResponse])
def list_cameras(cameras: Cameras, response: Response) -> list[PcCameraResponse]:
    response.headers["Cache-Control"] = "no-store"
    return [PcCameraResponse(index=c.index, label=c.label) for c in cameras.cameras()]


@admin_router.put("/camera", response_model=ScreenResponse)
def choose_camera(body: CameraChoice, cameras: Cameras, address: Address) -> ScreenResponse:
    if "index" in body.model_fields_set:
        cameras.choose(body.index)
    if body.capture_width is not None:
        cameras.set_capture_width(body.capture_width)
    return _screen_details(cameras, address)


def _screen_details(cameras: PcCameraService, address: TvAddress) -> ScreenResponse:
    return ScreenResponse(
        tv_url=address.url, camera_index=cameras.chosen(), capture_width=cameras.capture_width()
    )


@admin_router.get("/cameras/{index}.jpg", response_class=Response)
def camera_still(index: int, cameras: Cameras) -> Response:
    try:
        return _jpeg(cameras.preview(index, PREVIEW_WIDTH))
    except CameraUnavailableError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "camera unavailable") from exc


@admin_router.post("/tv-code", response_model=TvCodeResponse)
def tv_code(pairing: Pairing, address: Address, response: Response) -> TvCodeResponse:
    response.headers["Cache-Control"] = "no-store"
    code, ttl = pairing.new_code()
    return TvCodeResponse(code=code, expires_in_seconds=ttl, tv_url=address.url)
