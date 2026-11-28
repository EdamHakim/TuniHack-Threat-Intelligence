from datetime import date

from tunihack_ti.settings import REPO_ROOT, Settings, get_settings


def test_frozen_values():
    s = get_settings()
    assert s.split.train_end == date(2024, 12, 31)
    assert (s.split.validate_start, s.split.validate_end) == (date(2025, 1, 1), date(2025, 6, 30))
    assert (s.split.test_start, s.split.test_end) == (date(2025, 7, 1), date(2026, 6, 30))
    assert s.k == 20
    assert s.label_days == 90
    assert s.pool_days == 30


def test_paths_absolute_under_repo():
    s = get_settings()
    assert s.snapshot_dir == REPO_ROOT / "data" / "snapshot"
    assert s.profiles_path == REPO_ROOT / "config" / "profiles.yaml"


def test_settings_load_from_other_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert Settings().k == 20  # pyright: ignore[reportCallIssue]


def test_no_llm_key_is_fine(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    # _env_file=None ignores a developer's real .env; pyright cannot see BaseSettings kwargs
    assert Settings(_env_file=None).anthropic_api_key is None  # pyright: ignore[reportCallIssue]
