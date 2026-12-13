"""Booth API schemas (participant-safe: no files, storage or frame origin)."""

from __future__ import annotations

from typing import Annotated, Literal, cast

from pydantic import BaseModel, Field

from photobooth.modules.booth.domain import (
    BoothFrame,
    Footer,
    FrameMenu,
    FramePlan,
    PhotoSlot,
    StartScreen,
)

FrameIdField = Annotated[
    str, Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
]


class PhotoSlotResponse(BaseModel):
    """The shape of one photo in the finished output, so the booth can show that exact frame."""

    width: int = Field(description="Slot width in template pixels", examples=[810])
    height: int = Field(description="Slot height in template pixels", examples=[540])

    @classmethod
    def of(cls, slot: PhotoSlot) -> PhotoSlotResponse:
        return cls(width=slot.width, height=slot.height)


class FramePlanResponse(BaseModel):
    frame_id: str
    template_key: str
    layout_label: str = Field(examples=["2\u00d76"])
    captures: int = Field(description="Photos taken in the session")
    outputs: int = Field(description="Prints/strips made from them")
    photos_per_output: int
    output_capture_groups: list[list[int]]
    output_label: str | None = Field(description="e.g. '2 strips'; null for a single output")
    photo_slot: PhotoSlotResponse

    @classmethod
    def of(cls, plan: FramePlan) -> FramePlanResponse:
        return cls(
            frame_id=plan.frame_id,
            template_key=plan.template_key,
            layout_label=plan.layout_label,
            captures=plan.captures,
            outputs=plan.outputs,
            photos_per_output=plan.photos_per_output,
            output_capture_groups=[list(group) for group in plan.output_capture_groups],
            output_label=plan.output_label,
            photo_slot=PhotoSlotResponse.of(plan.photo_slot),
        )


class BoothFrameResponse(BaseModel):
    id: str
    name: str
    preview_url: str
    plan: FramePlanResponse

    @classmethod
    def of(cls, frame: BoothFrame) -> BoothFrameResponse:
        return cls(
            id=frame.frame_id,
            name=frame.name,
            preview_url=f"/api/booth/frames/{frame.frame_id}/preview.jpg?v={frame.version}",
            plan=FramePlanResponse.of(frame.plan),
        )


class StartScreenResponse(BaseModel):
    """Presentation data of the participant start screen, nothing else."""

    start_button_text: str
    logo_url: str | None = Field(description="The event logo, or null for the neutral mark")
    background_url: str | None = Field(description="The event background, or null for none")

    @classmethod
    def of(cls, screen: StartScreen) -> StartScreenResponse:
        def url(kind: str, version: str | None) -> str | None:
            return None if version is None else f"/api/booth/start/{kind}?v={version}"

        return cls(
            start_button_text=screen.start_text,
            logo_url=url("logo", screen.logo_version),
            background_url=url("background", screen.background_version),
        )


class FooterResponse(BaseModel):
    """The client's mark in the band at the bottom of the booth screens."""

    mode: Literal["text", "image", "none"]
    text: str
    image_url: str | None = Field(description="The uploaded mark when mode is image")
    height_pct: int = Field(description="Height of the mark as a share of the screen height")

    @classmethod
    def of(cls, footer: Footer) -> FooterResponse:
        image = None
        if footer.image_version is not None:
            image = f"/api/booth/start/footer?v={footer.image_version}"
        mode = cast(Literal["text", "image", "none"], footer.mode)
        return cls(mode=mode, text=footer.text, image_url=image, height_pct=footer.height_pct)


class FrameMenuResponse(BaseModel):
    frames: list[BoothFrameResponse] = Field(description="Offered frames in a stable order")
    layouts: list[str] = Field(description="Layouts with at least one offered frame")
    allow_surprise_me: bool
    theme: dict[str, str] = Field(description="Event theme tokens for the participant screens")
    start_screen: StartScreenResponse
    countdown_seconds: int = Field(description="Seconds counted down before each photo")
    footer: FooterResponse

    @classmethod
    def of(cls, menu: FrameMenu) -> FrameMenuResponse:
        return cls(
            frames=[BoothFrameResponse.of(frame) for frame in menu.frames],
            layouts=menu.layouts,
            allow_surprise_me=menu.allow_surprise_me,
            theme=dict(menu.theme_tokens),
            start_screen=StartScreenResponse.of(menu.start_screen),
            countdown_seconds=menu.countdown_seconds,
            footer=FooterResponse.of(menu.footer),
        )
