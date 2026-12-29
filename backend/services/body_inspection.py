"""Shared vehicle walk-around fields for vision, ad validation and the review form."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PARTS = {
    "front_bumper": "Front bumper",
    "hood": "Hood",
    "windshield": "Windshield",
    "roof": "Roof",
    "rear_window": "Rear window",
    "trunk": "Trunk / tailgate",
    "rear_bumper": "Rear bumper",
}
for side in ("left", "right"):
    for part, label in (
        ("headlight", "headlight"), ("front_fender", "front fender"),
        ("front_wheel", "front wheel"), ("mirror", "mirror"),
        ("front_door", "front door"), ("rear_door", "rear door"),
        ("rear_quarter", "rear quarter panel"), ("rear_wheel", "rear wheel"),
        ("taillight", "taillight"),
    ):
        PARTS[f"{side}_{part}"] = f"{side.title()} {label}"

CONDITIONS = {
    "not_visible": "Not visible",
    "not_applicable": "Not applicable",
    "unclear": "Needs review",
    "clear": "No visible damage",
    "scratch": "Scratched",
    "dent": "Dented",
    "crack": "Cracked",
    "paint_damage": "Paint damage",
    "rust": "Rust",
    "broken": "Broken / missing",
    "other": "Other damage",
}


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    condition: Literal[
        "not_visible", "not_applicable", "unclear", "clear", "scratch", "dent", "crack",
        "paint_damage", "rust", "broken", "other",
    ] = "not_visible"
    note: str = Field("", max_length=240)
    photo: int | None = Field(None, ge=1, le=6, strict=True)


class Inspection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    parts: dict[str, Finding] = Field(default_factory=dict)
    comments: str = Field("", max_length=1500)

    @field_validator("parts")
    @classmethod
    def validate_parts(cls, parts):
        if parts.keys() - PARTS.keys():
            raise ValueError("Unknown vehicle part")
        return parts


def photo_inspection(raw: object, photo_count: int) -> dict:
    """Only accept observations tied to an actual uploaded view."""
    results = raw if isinstance(raw, dict) else {}
    parts = {}
    for key in PARTS:
        entry = results.get(key)
        finding = Finding()
        if isinstance(entry, dict):
            condition = entry.get("condition")
            photo = entry.get("photo")
            note = entry.get("note")
            if type(photo) is int and 1 <= photo <= photo_count and condition not in ("not_visible", "not_applicable"):
                if not isinstance(condition, str) or condition not in CONDITIONS:
                    condition = "unclear"
                finding = Finding(
                    condition=condition,
                    photo=photo,
                    note=note[:240] if isinstance(note, str) else "",
                )
        parts[key] = finding
    return Inspection(parts=parts).model_dump()
