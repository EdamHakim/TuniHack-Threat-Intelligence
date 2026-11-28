import json

from tunihack_ti.settings import REPO_ROOT


def test_en_fr_same_keys():
    d = REPO_ROOT / "web" / "src" / "i18n"
    en = json.loads((d / "en.json").read_text(encoding="utf-8"))
    fr = json.loads((d / "fr.json").read_text(encoding="utf-8"))
    assert set(en) == set(fr)
    assert all(fr.values()), "empty French string"


def test_every_preset_profile_has_a_translated_name():
    from tunihack_ti.profiles import load_profiles

    en = json.loads((REPO_ROOT / "web" / "src" / "i18n" / "en.json").read_text(encoding="utf-8"))
    assert {f"profile.{pid}" for pid in load_profiles()} <= set(en)  # fr follows by parity


def test_every_key_the_ui_uses_is_translated():
    import re

    en = json.loads((REPO_ROOT / "web" / "src" / "i18n" / "en.json").read_text(encoding="utf-8"))
    used = {
        k
        for f in (REPO_ROOT / "web" / "src").glob("*.tsx")
        for k in re.findall(r"\bt\('([\w.-]+)'", f.read_text(encoding="utf-8"))
    }
    assert used and used <= set(en), sorted(used - set(en))


def test_every_reason_code_has_a_template():
    import re

    en = json.loads((REPO_ROOT / "web" / "src" / "i18n" / "en.json").read_text(encoding="utf-8"))
    src = (REPO_ROOT / "src" / "tunihack_ti").rglob("*.py")
    codes = {c for f in src for c in re.findall(r'code="(\w+)"', f.read_text(encoding="utf-8"))}
    assert codes and {f"reason.{c}" for c in codes} <= set(en), codes
