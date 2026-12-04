"""FastAPI glue: typed service lookup from the composition root and device authentication."""

from __future__ import annotations

import hashlib
import re
import threading
from collections.abc import Callable
from typing import Any, cast

from fastapi import HTTPException, Request, status

from photobooth.core.kiosk_pairing import (
    LAUNCHER_HEADER,
    DeviceCredentialRegistry,
    LauncherCredential,
)

REGISTRY_STATE_KEY = "service_registry"
DEVICE_KEY_HEADER = "X-Photobooth-Device-Key"
# The booth browser's own durable id (random, URL-safe, made once and kept through re-pairing).
BOOTH_HEADER = "X-Photobooth-Booth"
_BOOTH_ID = re.compile(r"^[A-Za-z0-9_-]{22,64}$")
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


class ServiceRegistry:
    """Maps a service type to its instance. Filled only by the composition root."""

    def __init__(self) -> None:
        self._services: dict[type[Any], object] = {}

    def register[T](self, kind: type[T], instance: T) -> None:
        self._services[kind] = instance

    def get[T](self, kind: type[T]) -> T:
        try:
            return cast(T, self._services[kind])
        except KeyError as exc:
            raise LookupError(f"service not registered: {kind.__name__}") from exc


def provide[T](kind: type[T]) -> Callable[[Request], T]:
    """FastAPI dependency factory: `Depends(provide(SystemService))`."""

    def _dependency(request: Request) -> T:
        registry = cast(ServiceRegistry, getattr(request.app.state, REGISTRY_STATE_KEY))
        return registry.get(kind)

    _dependency.__name__ = f"provide_{kind.__name__}"
    return _dependency


class DeviceCookieSettings:
    """Instance-scoped device cookie name and the exact browser origins allowed to mutate."""

    def __init__(self, cookie_name: str, allowed_origins: frozenset[str] = frozenset()) -> None:
        self.cookie_name = cookie_name
        self.allowed_origins = allowed_origins


def is_screen_request(request: Request) -> bool:
    return bool(getattr(request.state, "screen_listener", False))


def device_cookie_name(request: Request, settings: DeviceCookieSettings) -> str:
    return settings.cookie_name + "_tv" if is_screen_request(request) else settings.cookie_name


def require_device(request: Request) -> None:
    """Dependency for every booth/admin route.

    - Always: the paired device cookie (401).
    - Unsafe methods: exact Origin allowlist and the device key header issued with this cookie
      (403). Cookies are shared across ports of 127.0.0.1, so any local server the browser visits
      can capture the cookie; the key lives only in the UI origin storage and no endpoint returns
      it, so a captured cookie (with any forged Origin) can not mutate.
    """
    registry = cast(ServiceRegistry, getattr(request.app.state, REGISTRY_STATE_KEY))
    settings = registry.get(DeviceCookieSettings)
    credentials = registry.get(DeviceCredentialRegistry)
    screen = is_screen_request(request)
    device = request.cookies.get(device_cookie_name(request, settings))
    if not credentials.verify(device, screen=screen):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="device not paired")
    if request.method in SAFE_METHODS:
        return
    origin = request.headers.get("origin")
    if origin is None or origin not in settings.allowed_origins:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="origin not allowed")
    if not credentials.verify_key(device, request.headers.get(DEVICE_KEY_HEADER), screen=screen):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="device key invalid")


def device_identity(request: Request) -> str:
    """A stable name for the booth browser, so a visit belongs to the booth that started it.

    The pairing cookie proves the request may act at all (checked by `require_device`) but is
    renewed at every restart, so it can not name the owner of a visit across a restart. The booth
    browser therefore also sends its own random booth id, kept in that browser's storage only and
    kept through re-pairing: after a restart the re-paired booth still owns its visits (it can
    resume one, or show a delivered visit's link again). A second browser has its own id, so it
    still can not read or continue somebody else's visit. Neither secret is stored: only this
    digest is. A client without a booth id is named by its cookie, as before.
    """
    registry = cast(ServiceRegistry, getattr(request.app.state, REGISTRY_STATE_KEY))
    cookie = request.cookies.get(device_cookie_name(request, registry.get(DeviceCookieSettings)))
    if cookie is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="device not paired")
    by_cookie = hashlib.sha256(cookie.encode()).hexdigest()[:32]
    bindings = registry.get(BoothBindings)
    booth = request.headers.get(BOOTH_HEADER)
    if booth is not None and _BOOTH_ID.fullmatch(booth):
        identity = hashlib.sha256(f"booth:{booth}".encode()).hexdigest()[:32]
        # Remembered for this pairing, so requests that can not carry a header (an <img> of a
        # photo) are still recognised as this booth's.
        bindings.bind(by_cookie, identity)
        return identity
    return bindings.get(by_cookie) or by_cookie


class BoothBindings:
    """Which booth id a pairing cookie last spoke for (process memory; pairings end at restart)."""

    _LIMIT = 256

    def __init__(self) -> None:
        self._bound: dict[str, str] = {}
        self._lock = threading.Lock()

    def bind(self, cookie_digest: str, identity: str) -> None:
        with self._lock:
            self._bound.pop(cookie_digest, None)
            self._bound[cookie_digest] = identity
            while len(self._bound) > self._LIMIT:
                self._bound.pop(next(iter(self._bound)))

    def get(self, cookie_digest: str) -> str | None:
        with self._lock:
            return self._bound.get(cookie_digest)


def require_launcher(request: Request) -> None:
    """Dependency for launcher-only mutations (pairing-code rotation)."""
    registry = cast(ServiceRegistry, getattr(request.app.state, REGISTRY_STATE_KEY))
    if not registry.get(LauncherCredential).verify(request.headers.get(LAUNCHER_HEADER)):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="launcher credential required"
        )


def is_device_paired(request: Request) -> bool:
    """Whether the request carries a valid device cookie (reveals no secret)."""
    registry = cast(ServiceRegistry, getattr(request.app.state, REGISTRY_STATE_KEY))
    cookie = device_cookie_name(request, registry.get(DeviceCookieSettings))
    return registry.get(DeviceCredentialRegistry).verify(
        request.cookies.get(cookie), screen=is_screen_request(request)
    )
