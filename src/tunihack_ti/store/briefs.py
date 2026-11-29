"""F15 saved story briefs: one JSON file per (story, day, language), so the demo runs offline
once a brief has been written."""

import os
import re
from datetime import date
from pathlib import Path

from tunihack_ti.api.schemas import StoryBrief

# the story id becomes a file name, so only a plain CVE id is allowed (no path tricks)
STORY_ID = re.compile(r"CVE-\d{4}-\d{4,}")
LANGS = frozenset({"en", "fr"})


def _path(dir: Path, story_id: str, as_of: date, lang: str) -> Path:
    if not STORY_ID.fullmatch(story_id) or lang not in LANGS:
        raise ValueError(f"bad brief key: {story_id!r}, {lang!r}")
    return dir / f"{story_id}_{as_of.isoformat()}_{lang}.json"


def read_brief(dir: Path, story_id: str, as_of: date, lang: str) -> StoryBrief | None:
    path = _path(dir, story_id, as_of, lang)
    if not path.exists():
        return None
    brief = StoryBrief.model_validate_json(path.read_text("utf-8"))
    return brief.model_copy(update={"cached": True})


def write_brief(dir: Path, story_id: str, as_of: date, lang: str, brief: StoryBrief) -> None:
    """Atomic: temp file, then replace."""
    path = _path(dir, story_id, as_of, lang)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(brief.model_copy(update={"cached": False}).model_dump_json(indent=2), "utf-8")
    os.replace(tmp, path)
