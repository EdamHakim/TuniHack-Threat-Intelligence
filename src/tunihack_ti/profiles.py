"""Preset profiles: ticked product families with a criticality tag (F1)."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, TypeAdapter

from tunihack_ti.settings import get_settings

Criticality = Literal["internet-facing", "internal", "dev-only"]
WEIGHTS: dict[str, float] = {"internet-facing": 1.0, "internal": 0.6, "dev-only": 0.3}


class Asset(BaseModel):
    family: str
    criticality: Criticality


class Profile(BaseModel):
    id: str
    name: str
    assets: list[Asset]


def load_profiles(path: Path | None = None) -> dict[str, Profile]:
    path = path or get_settings().profiles_path
    items = TypeAdapter(list[Profile]).validate_python(yaml.safe_load(path.read_text("utf-8")))
    profiles: dict[str, Profile] = {}
    for p in items:
        if p.id in profiles:
            raise ValueError(f"duplicate profile id: {p.id}")
        profiles[p.id] = p
    return profiles
