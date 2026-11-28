import json

from tunihack_ti.settings import REPO_ROOT


def test_en_fr_same_keys():
    d = REPO_ROOT / "web" / "src" / "i18n"
    en = json.loads((d / "en.json").read_text(encoding="utf-8"))
    fr = json.loads((d / "fr.json").read_text(encoding="utf-8"))
    assert set(en) == set(fr)
    assert all(fr.values()), "empty French string"
