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


def test_env_cannot_override_frozen_values(monkeypatch):
    for name, value in {"K": "5", "LABEL_DAYS": "7", "POOL_DAYS": "1"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("SPLIT", '{"train_end": "2030-01-01"}')
    s = Settings(_env_file=None)  # pyright: ignore[reportCallIssue]
    assert (s.k, s.label_days, s.pool_days) == (20, 90, 30)
    assert s.split.train_end == date(2024, 12, 31)


def test_dotenv_cannot_override_frozen_values(tmp_path):
    env = tmp_path / ".env"
    env.write_text("K=5\nPOOL_DAYS=1\n")
    s = Settings(_env_file=env)  # pyright: ignore[reportCallIssue]
    assert (s.k, s.pool_days) == (20, 30)


def test_env_still_supplies_the_llm_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    s = Settings(_env_file=None)  # pyright: ignore[reportCallIssue]
    assert s.anthropic_api_key is not None
    assert s.anthropic_api_key.get_secret_value() == "test-key"


def test_model_section():
    m = get_settings().model
    assert m.dir == REPO_ROOT / "data" / "model"
    assert m.selection_out == REPO_ROOT / "eval" / "model_selection.json"
    assert (m.train_start, m.select_train_end, m.final_train_end) == (
        date(2023, 4, 5),
        date(2024, 10, 2),
        date(2025, 4, 1),
    )
    assert (m.stride_days, m.top_cwes, m.contested_spread) == (5, 12, 0.6)
