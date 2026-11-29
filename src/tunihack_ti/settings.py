from datetime import date
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, FiniteFloat, HttpUrl, SecretStr, field_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class Split(BaseModel):
    train_end: date
    validate_start: date
    validate_end: date
    test_start: date
    test_end: date


class Ingest(BaseModel):
    start: date
    end: date | None = None  # None means today
    history_since: date  # first update run; CNA edits before it are not kept
    raw_dir: Path
    workers: int = Field(gt=0)
    kev_url: str
    epss_url: str
    cvelist_release_url: str
    poc_url: str
    vulnrichment_url: str
    nvd_url: str
    certfr_url: str
    ancs_url: str

    @field_validator("raw_dir")
    @classmethod
    def _under_repo(cls, p: Path) -> Path:
        return p if p.is_absolute() else REPO_ROOT / p


class Rank(BaseModel):
    """F5 ranking. Not frozen, except `families.yaml` itself (see its header)."""

    families_path: Path
    likelihood: str  # a name in rank.likelihood.SOURCES
    plugin_weight: FiniteFloat = Field(gt=0, le=1)
    fuzzy_max_edits: int = Field(ge=0)
    fuzzy_min_len: int = Field(ge=1)
    cache_size: int = Field(ge=1)

    @field_validator("families_path")
    @classmethod
    def _under_repo(cls, p: Path) -> Path:
        return p if p.is_absolute() else REPO_ROOT / p


class Evaluate(BaseModel):
    """E1 evidence. Not frozen: changing it changes only the interval width and file location."""

    out_dir: Path
    bootstrap_reps: int = Field(ge=100)
    seed: int

    @field_validator("out_dir")
    @classmethod
    def _under_repo(cls, p: Path) -> Path:
        return p if p.is_absolute() else REPO_ROOT / p


class ModelConfig(BaseModel):
    """F4 exploitation model. Not frozen."""

    dir: Path
    train_start: date
    select_train_end: date
    final_train_end: date
    stride_days: int = Field(ge=1)
    top_cwes: int = Field(ge=0)
    contested_spread: FiniteFloat = Field(gt=0, le=1)
    selection_out: Path

    @field_validator("dir", "selection_out")
    @classmethod
    def _under_repo(cls, p: Path) -> Path:
        return p if p.is_absolute() else REPO_ROOT / p


class Trends(BaseModel):
    """F7 burst detection. Not frozen; tune on validation behaviour only."""

    history_days: int = Field(ge=7)
    alpha: FiniteFloat = Field(gt=0, le=1)
    drift: FiniteFloat = Field(ge=0)
    threshold: FiniteFloat = Field(gt=0)
    min_count: int = Field(ge=1)
    ewma_floor: FiniteFloat = Field(gt=0)
    momentum_bonus: FiniteFloat = Field(ge=1)


class Assistant(BaseModel):
    """F10 grounded Q&A. Not frozen; it never touches the ranking."""

    model: str
    max_tokens: int = Field(ge=256)
    timeout_s: FiniteFloat = Field(gt=0)
    max_retries: int = Field(ge=0)
    reasoning_effort: Literal["minimal", "low", "medium", "high"]
    briefs_dir: Path  # F15 saved story briefs, committed so the demo runs offline
    api_base: HttpUrl | None = None  # LiteLLM proxy URL; None calls the provider directly

    @field_validator("briefs_dir")
    @classmethod
    def _under_repo(cls, p: Path) -> Path:
        return p if p.is_absolute() else REPO_ROOT / p


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    split: Split
    k: int
    label_days: int
    pool_days: int
    snapshot_dir: Path
    profiles_path: Path
    ingest: Ingest
    rank: Rank
    evaluate: Evaluate
    trends: Trends
    assistant: Assistant
    model: ModelConfig
    llm_api_key: SecretStr | None = Field(default=None, validation_alias="LLM_API_KEY")

    @field_validator("snapshot_dir", "profiles_path")
    @classmethod
    def _under_repo(cls, p: Path) -> Path:
        return p if p.is_absolute() else REPO_ROOT / p

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        yaml = YamlConfigSettingsSource(
            settings_cls, yaml_file=REPO_ROOT / "config" / "settings.yaml"
        )
        # YAML before env: a stray K=... must never change a frozen value (#21); env and .env
        # only fill fields the YAML leaves out, i.e. secrets such as LLM_API_KEY
        return (init_settings, yaml, env_settings, dotenv_settings)


@cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]  # fields come from settings.yaml
