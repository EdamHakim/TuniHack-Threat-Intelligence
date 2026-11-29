"""F15 saved briefs: one JSON file per story, day and language, read back as cached."""

from datetime import date

import pytest

from tunihack_ti.api.schemas import BriefSentence, StoryBrief
from tunihack_ti.store import read_brief, write_brief

D = date(2025, 3, 10)
CVE = "CVE-2025-0001"
BRIEF = StoryBrief(
    sentences=[BriefSentence(text="Acme flaw.", source_id=CVE, source="CVE.org", date=D)],
    grounded=True,
)


def test_round_trip_marks_cached(tmp_path):
    write_brief(tmp_path, CVE, D, "en", BRIEF)
    got = read_brief(tmp_path, CVE, D, "en")
    assert got is not None and got.sentences == BRIEF.sentences and got.cached is True


def test_missing_brief_is_none(tmp_path):
    assert read_brief(tmp_path, CVE, D, "en") is None


def test_day_and_language_are_separate_keys(tmp_path):
    write_brief(tmp_path, CVE, D, "fr", BRIEF)
    write_brief(tmp_path, CVE, date(2025, 3, 11), "en", BRIEF)
    assert read_brief(tmp_path, CVE, D, "en") is None


@pytest.mark.parametrize("bad", ["../x", "CVE-2025-1/../../a", "CVE-2025-0001/../x"])
def test_bad_story_id_is_refused(tmp_path, bad):
    with pytest.raises(ValueError):
        write_brief(tmp_path, bad, D, "en", BRIEF)
    with pytest.raises(ValueError):
        read_brief(tmp_path, bad, D, "en")


def test_bad_language_is_refused(tmp_path):
    with pytest.raises(ValueError):
        read_brief(tmp_path, CVE, D, "../de")
