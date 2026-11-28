# Repo Skeleton Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Freeze the presets and the pre-registration first, then stand up the repo skeleton: Python package with checks green, frozen settings, the preset loader, the API contract served as typed stubs, a bilingual React shell, and DISCLOSURE.md.

**Architecture:** One `uv` Python package (`src/tunihack_ti/`) with empty area subpackages, including `store`, the only module allowed to touch the database. Settings come from `config/settings.yaml`, presets from `config/profiles.yaml`. FastAPI serves every DESIGN §5 endpoint with its final response model; data-backed endpoints return empty lists until their features land, so the frontend can build against the real shapes. `web/` is a Vite React TS app proxying `/api` to the backend.

**Tech Stack:** Python 3.12, uv, ruff, basedpyright, pytest, pydantic + pydantic-settings, PyYAML, FastAPI, httpx (TestClient); Node 22, Vite, React, TypeScript.

**Spec:** `docs/DESIGN.md` (§3 key decisions, §4 evaluation, §5 API) and `AGENTS.md`. Read both before starting.

## Global Constraints

- Python `3.12` (pin in `.python-version`; uv already has cpython-3.12.12 installed).
- Package import name `tunihack_ti`, distribution name `tunihack-ti`, src layout.
- Area subpackages exactly: `ingest`, `correlate`, `model`, `rank`, `trends`, `api`, `store`. Only `store` may import `duckdb` (DESIGN §3 decision 12).
- Frozen values: train end `2024-12-31`; validate `2025-01-01`→`2025-06-30`; test `2025-07-01`→`2026-06-30`; `K = 20`; label window `90` days; ranking pool `30` days.
- Criticality weights: `internet-facing` 1.0, `internal` 0.6, `dev-only` 0.3.
- Before every commit: `make fmt` (`uv run ruff format .`), then `make check` (`uv run ruff check . && uv run ruff format --check . && uv run basedpyright && uv run pytest`).
- No hard-coded UI strings: all text in `web/src/i18n/en.json` and `fr.json`.
- Commits: Conventional Commits, ≤ 72 chars, no AI co-author trailers or "Generated with" lines.
- Work on branch `chore/repo-skeleton`, cut from `main` after `main` holds the 28 Nov design commit (`docs: cut design to key decisions and close data leaks`).
- Never commit `.env`, `data/raw/`, `*.duckdb`.

## Review Focus

1. **Running from another working directory** (e.g. `cd web && uv run pytest ..`, or uvicorn started from `src/`): settings and profiles must still load, because paths resolve from the repo root, not the cwd. → Task 2 `test_settings_load_from_other_cwd`.
2. **A typo in `profiles.yaml`** (criticality `internet_facing`, duplicate profile id): loading must fail loudly, not silently weight 0. → Task 3 `test_bad_criticality_rejected`, `test_duplicate_profile_id_rejected`.
3. **`as_of` in the future**: a point-in-time system has no data after today; the API returns 422, not an empty ranking that looks like "nothing to worry about". → Task 4 `test_future_as_of_rejected`.
4. **Unknown profile id**: 404 with the id in the message, not an empty list. → Task 4 `test_unknown_profile_404`.
5. **No LLM key set**: the app starts and every other endpoint works; `/ask` alone answers 503. → Task 4 `test_ask_without_key_503`.

---

### Task 0: Freeze the presets and commit the pre-registration

Do this first: both must be in git before anyone looks at test-window KEV entries. **Blocked until the team confirms the criticality table and the success bar.**

**Files:**
- Create: `config/profiles.yaml`
- Modify: `README.md` (the "Our objective (pre-registered)" section)

- [ ] **Step 1: Branch** — `git switch main && git switch -c chore/repo-skeleton`. Check `git log --oneline -1 main` shows the 28 Nov design commit.

- [ ] **Step 2: Write `config/profiles.yaml`** — a YAML list, one entry per preset, assets in exactly this order, each `{family, criticality}`:

| Profile id | Name | Assets in order (criticality) |
|---|---|---|
| `ecommerce-sme` | Tunisian e-commerce SME | WordPress (internet-facing), WooCommerce (internet-facing), PHP (internet-facing), MySQL (internal), Nginx (internet-facing), Fortinet VPN (internet-facing), Windows Server (internal) |
| `ai-startup` | AI startup | Ollama (internet-facing), vLLM (internet-facing), LangChain (dev-only), Langflow (internet-facing), ComfyUI (internal) |
| `accounting-office` | Accounting office | Microsoft Exchange Server (internet-facing), Windows Server (internal), Progress MOVEit Transfer (internet-facing), Citrix NetScaler ADC (internet-facing), Palo Alto PAN-OS (internet-facing) |

"Python stack" and "Docker" from the first draft are dropped: too vague to match a CVE's vendor/product (DESIGN §3).
Header comment: `# FROZEN on <commit date>. Never edit after anyone has looked at test-window KEV entries (AGENTS.md).`

- [ ] **Step 3: Pre-registration** — replace the README "Our objective (pre-registered)" text with the bullets of DESIGN §4, copied word for word so the two never disagree. Keep "N days" as the unknown it is.

- [ ] **Step 4: Verify** — `python -c "import yaml,sys; d=yaml.safe_load(open('config/profiles.yaml')); print([p['id'] for p in d])"` prints the three ids; `git diff README.md` shows only the objective section changed.

- [ ] **Step 5: Commit** — `git add config/profiles.yaml README.md && git commit -m "docs: freeze preset profiles and pre-register the evaluation"`. The commit timestamp is the proof; never amend it.

---

### Task 1: Python project and checks

**Files:**
- Create: `.python-version`, `pyproject.toml`, `uv.lock` (generated), `Makefile`
- Create: `src/tunihack_ti/__init__.py`, `src/tunihack_ti/{ingest,correlate,model,rank,trends,api,store}/__init__.py`
- Create: `tests/test_package.py`, `data/snapshot/.gitkeep`, `eval/.gitkeep`

**Interfaces:**
- Produces: importable `tunihack_ti` with `__version__: str = "0.1.0"`; `make fmt` formats, `make check` runs all four checks.

- [ ] **Step 1: Init the project**

Run: `uv init --lib --name tunihack-ti --python 3.12 .` Keep the existing `README.md` and `.gitignore` untouched (revert them if uv changed them). Keep `py.typed`, delete the sample `hello()` function, and make `__version__ = "0.1.0"` the only content of `src/tunihack_ti/__init__.py`.
Then: `uv add pydantic pydantic-settings pyyaml fastapi "uvicorn[standard]" httpx` and `uv add --dev ruff basedpyright pytest types-pyyaml`.
Do not add ML or storage deps (lightgbm, xgboost, shap, duckdb…) here; the task that first uses each adds it.

- [ ] **Step 2: Tool config in `pyproject.toml`**

```toml
[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "SIM"]

[tool.basedpyright]
pythonVersion = "3.12"
typeCheckingMode = "standard"
include = ["src", "tests"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

- [ ] **Step 3: Write the failing test** `tests/test_package.py`

```python
import importlib


def test_areas_importable():
    for area in ["ingest", "correlate", "model", "rank", "trends", "api", "store"]:
        importlib.import_module(f"tunihack_ti.{area}")


def test_version():
    import tunihack_ti

    assert tunihack_ti.__version__ == "0.1.0"
```

- [ ] **Step 4: Run it, expect FAIL** (`ModuleNotFoundError: tunihack_ti.ingest`): `uv run pytest tests/test_package.py -v`

- [ ] **Step 5: Create the seven empty `__init__.py` files and the two `.gitkeep` files.** `store/__init__.py` gets one docstring line: `"""The only module that talks to the database (DESIGN §3, decision 12)."""`

- [ ] **Step 6: `Makefile`** with targets `fmt` (`uv run ruff format .`), `check` (the four Global-Constraints commands) and `test` (`uv run pytest`). Each target is only `uv run …` lines, so a teammate without `make` can copy them. No `evidence` target yet; E1 adds it.

- [ ] **Step 7: Run `make fmt && make check`, expect all green.**

- [ ] **Step 8: Commit**

```bash
git add .python-version pyproject.toml uv.lock Makefile src tests data/snapshot/.gitkeep eval/.gitkeep
git commit -m "build: add uv python package skeleton with checks"
```

---

### Task 2: Settings from `config/settings.yaml`

**Files:**
- Create: `config/settings.yaml`, `src/tunihack_ti/settings.py`, `.env.example`
- Test: `tests/test_settings.py`

**Interfaces:**
- Produces:
  - `REPO_ROOT: Path` (= `Path(__file__).resolve().parents[2]`)
  - `class Split(BaseModel)`: `train_end: date`, `validate_start: date`, `validate_end: date`, `test_start: date`, `test_end: date`
  - `class Settings(BaseSettings)`: `split: Split`, `k: int`, `label_days: int`, `pool_days: int`, `snapshot_dir: Path`, `profiles_path: Path`, `anthropic_api_key: SecretStr | None = None`
  - `get_settings() -> Settings` (cached with `functools.cache`)

- [ ] **Step 1: Write the failing tests**

```python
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
    assert Settings().k == 20


def test_no_llm_key_is_fine(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert Settings(_env_file=None).anthropic_api_key is None  # ignore a developer's real .env
```

- [ ] **Step 2: Run, expect FAIL** (`ModuleNotFoundError: tunihack_ti.settings`): `uv run pytest tests/test_settings.py -v`

- [ ] **Step 3: Write `config/settings.yaml`** with keys `split` (the five dates above), `k: 20`, `label_days: 90`, `pool_days: 30`, `snapshot_dir: data/snapshot`, `profiles_path: config/profiles.yaml`. Header comment: `# frozen: split, k, label_days, pool_days — do not change (AGENTS.md)`.

- [ ] **Step 4: Implement `settings.py`**

Override `settings_customise_sources` to return `(init_settings, env_settings, dotenv_settings, YamlConfigSettingsSource(settings_cls, yaml_file=REPO_ROOT / "config" / "settings.yaml"))`. `model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")`. `anthropic_api_key` uses `validation_alias="ANTHROPIC_API_KEY"`. A `field_validator` on `snapshot_dir` and `profiles_path` makes relative paths `REPO_ROOT / p`.

- [ ] **Step 5: `.env.example`** containing only `ANTHROPIC_API_KEY=`.

- [ ] **Step 6: Run `make fmt && make check`, expect green.**

- [ ] **Step 7: Commit** — `git add config/settings.yaml src/tunihack_ti/settings.py tests/test_settings.py .env.example` then `git commit -m "feat(config): load frozen settings from settings.yaml"`

---

### Task 3: Preset profile loader (F1, data part)

`config/profiles.yaml` is already frozen by Task 0. **Do not edit it**; if a test disagrees with the file, the test is wrong.

**Files:**
- Create: `src/tunihack_ti/profiles.py`
- Test: `tests/profiles/test_profiles.py`

**Interfaces:**
- Consumes: `get_settings().profiles_path`
- Produces:
  - `Criticality = Literal["internet-facing", "internal", "dev-only"]`
  - `WEIGHTS: dict[str, float] = {"internet-facing": 1.0, "internal": 0.6, "dev-only": 0.3}`
  - `class Asset(BaseModel)`: `family: str`, `criticality: Criticality`
  - `class Profile(BaseModel)`: `id: str`, `name: str`, `assets: list[Asset]`
  - `load_profiles(path: Path | None = None) -> dict[str, Profile]` — keyed by id, raises `ValueError` on duplicate id; pydantic raises on bad criticality.

- [ ] **Step 1: Write the failing tests**

```python
import pytest
from pydantic import ValidationError

from tunihack_ti.profiles import WEIGHTS, load_profiles


def test_three_presets():
    assert set(load_profiles()) == {"ecommerce-sme", "ai-startup", "accounting-office"}


def test_preset_families_match_design():
    p = load_profiles()

    def fam(pid: str) -> list[str]:
        return [a.family for a in p[pid].assets]

    assert fam("ecommerce-sme") == [
        "WordPress", "WooCommerce", "PHP", "MySQL", "Nginx", "Fortinet VPN", "Windows Server",
    ]
    assert fam("ai-startup") == ["Ollama", "vLLM", "LangChain", "Langflow", "ComfyUI"]
    assert fam("accounting-office") == [
        "Microsoft Exchange Server", "Windows Server", "Progress MOVEit Transfer",
        "Citrix NetScaler ADC", "Palo Alto PAN-OS",
    ]


def test_weights():
    assert WEIGHTS == {"internet-facing": 1.0, "internal": 0.6, "dev-only": 0.3}


def test_bad_criticality_rejected(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("- id: x\n  name: X\n  assets:\n    - {family: A, criticality: internet_facing}\n")
    with pytest.raises(ValidationError):
        load_profiles(f)


def test_duplicate_profile_id_rejected(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("- {id: x, name: X, assets: []}\n- {id: x, name: Y, assets: []}\n")
    with pytest.raises(ValueError, match="x"):
        load_profiles(f)
```

- [ ] **Step 2: Run, expect FAIL**: `uv run pytest tests/profiles -v`

- [ ] **Step 3: Implement `profiles.py`** — `yaml.safe_load`, `TypeAdapter(list[Profile]).validate_python`, then build the dict, raising `ValueError(f"duplicate profile id: {id}")`.

- [ ] **Step 4: Run `make fmt && make check`, expect green.**

- [ ] **Step 5: Commit** — `git add src/tunihack_ti/profiles.py tests/profiles && git commit -m "feat(profiles): load and validate the frozen preset profiles"`

---

### Task 4: API contract as typed stubs (DESIGN §5)

**Files:**
- Create: `src/tunihack_ti/api/schemas.py`, `src/tunihack_ti/api/main.py`
- Test: `tests/api/test_contract.py`

**Interfaces:**
- Consumes: `load_profiles()`, `Profile`, `get_settings()`
- Produces (`schemas.py`, all pydantic `BaseModel`; the frontend codes against these):
  - `ReasonCode`: `code: str`, `value: float | str | None`, `source: str`, `seen_on: date | None` — the frontend renders text from `code`; backend never sends sentences. (Not `date: date`: a field named like its type is a pydantic trap.)
  - `ScoreBreakdown`: `likelihood: float`, `relevance: float`, `momentum: float`, `score: float`
  - `StoryItem`: `id: str`, `kind: Literal["cve", "advisory", "poc", "kev"]`, `source: str`, `first_seen: date`, `url: str`
  - `StorySummary`: `id: str`, `title: str`, `score: ScoreBreakdown`, `reasons: list[ReasonCode]`, `matched_families: list[str]`, `contested: bool`, `emerging: bool`
  - `StoryDetail(StorySummary)`: `members: list[StoryItem]` (sorted by `first_seen`; this is the timeline)
  - `RankResponse` (profile given): `profile: str`, `as_of: date`, `k: int`, `stories: list[StorySummary]`, `global_watch: list[StorySummary]`
  - `RankedCve`: `cve_id: str`, `score: ScoreBreakdown`, `reasons: list[ReasonCode]`, `contested: bool`
  - `GlobalRankResponse` (no profile; the evaluated CVE-level ranking): `as_of: date`, `k: int`, `cves: list[RankedCve]`
  - `TrendAlarm`: `key: str`, `kind: Literal["family", "cwe"]`, `since: date`, `statistic: float`; `TrendsResponse`: `as_of: date`, `alarms: list[TrendAlarm]`
  - `GraphNode`: `id: str`, `kind: Literal["asset", "story", "item"]`, `label: str`, `score: float | None`; `GraphEdge`: `source: str`, `target: str`; `GraphResponse`: `nodes`, `edges`
  - `ReplayEvent`: `cve_id: str`, `kev_date: date`, `first_top20: date | None`, `lead_days: int | None`; `ReplayResponse`: `events: list[ReplayEvent]`
  - `EvaluationResponse`: `metrics: dict[str, float]`, `misses: list[ReplayEvent]`
  - `AskRequest`: `question: str`, `profile: str | None`, `as_of: date`; `AskResponse`: `answer: str`, `story_ids: list[str]`
- Produces (`main.py`): `app: FastAPI` with
  - `GET /profiles -> list[Profile]`, `POST /profiles -> Profile` (in-memory store seeded from `load_profiles()`; 409 if id exists)
  - `GET /rank?profile=&as_of=&k=` (`k: int = Query(20, ge=1, le=100)`) → `RankResponse` with a profile, `GlobalRankResponse` without (`response_model=RankResponse | GlobalRankResponse`)
  - `GET /stories/{id}?as_of=` → `StoryDetail` (404 until F3 lands)
  - `GET /trends?profile=&as_of=`, `GET /graph?profile=&as_of=`, `GET /replay/events?profile=&from=&to=` (`from` via `Query(alias="from")`), `GET /evaluation`, `POST /ask`
  - Shared dependencies: `as_of` after `date.today()` → 422 `"as_of is in the future"`; unknown `profile` → 404 `f"unknown profile: {id}"`. `/ask` → 503 when `anthropic_api_key` is None, else 501 until F10. Endpoints get settings through `Depends(get_settings)` so tests can override them.
  - Data-backed endpoints return their model with empty lists. Each stub carries `# shortcut: empty stub, replaced by <feature id>`.

- [ ] **Step 1: Write the failing tests** (FastAPI `TestClient`)

```python
from datetime import date, timedelta

from fastapi.testclient import TestClient

from tunihack_ti.api.main import app
from tunihack_ti.settings import get_settings

c = TestClient(app)
D = "2025-08-01"
PRESETS = {"ecommerce-sme", "ai-startup", "accounting-office"}


def test_profiles_lists_presets():
    assert {p["id"] for p in c.get("/profiles").json()} >= PRESETS


def test_post_duplicate_profile_409():
    r = c.post("/profiles", json={"id": "ai-startup", "name": "Dup", "assets": []})
    assert r.status_code == 409


def test_rank_shape_default_k():
    r = c.get("/rank", params={"profile": "ai-startup", "as_of": D}).json()
    assert r == {"profile": "ai-startup", "as_of": D, "k": 20, "stories": [], "global_watch": []}


def test_rank_global_is_cve_level():
    assert c.get("/rank", params={"as_of": D}).json() == {"as_of": D, "k": 20, "cves": []}


def test_future_as_of_rejected():
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert c.get("/rank", params={"as_of": tomorrow}).status_code == 422


def test_unknown_profile_404():
    r = c.get("/rank", params={"profile": "nope", "as_of": D})
    assert r.status_code == 404 and "nope" in r.json()["detail"]


def test_k_bounds():
    assert c.get("/rank", params={"as_of": D, "k": 0}).status_code == 422


def test_ask_without_key_503():
    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(
        update={"anthropic_api_key": None}
    )
    try:
        r = c.post("/ask", json={"question": "q", "profile": None, "as_of": D})
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 503


def test_other_stubs_respond():
    for path in ["/trends", "/graph"]:
        assert c.get(path, params={"as_of": D}).status_code == 200
    assert c.get("/replay/events", params={"from": "2025-07-01", "to": D}).json() == {"events": []}
    assert c.get("/evaluation").json() == {"metrics": {}, "misses": []}
```

- [ ] **Step 2: Run, expect FAIL**: `uv run pytest tests/api -v`
- [ ] **Step 3: Implement `schemas.py` and `main.py`** per the Interfaces block.
- [ ] **Step 4: Run `make fmt && make check`, expect green.** Then smoke: `uv run uvicorn tunihack_ti.api.main:app` and open `http://localhost:8000/docs`; every endpoint listed.
- [ ] **Step 5: Commit** — `git add src/tunihack_ti/api tests/api && git commit -m "feat(api): serve the design api contract as typed stubs"`

---

### Task 5: Bilingual frontend shell

**Files:**
- Create: `web/` (Vite react-ts template), `web/src/i18n/en.json`, `web/src/i18n/fr.json`, `web/src/i18n/index.tsx`
- Modify: `web/src/App.tsx`, `web/vite.config.ts`
- Test: `tests/web/test_i18n_parity.py`

**Interfaces:**
- Consumes: `GET /profiles` (via `/api/profiles`)
- Produces: `I18nProvider`, `useT(): { t: (key: string) => string; lang: "en" | "fr"; setLang: (l: "en" | "fr") => void }` in `web/src/i18n/index.tsx`. Flat dotted keys (`"app.title"`). A missing key renders the key itself, so gaps are visible. Language persists in `localStorage` (wrapped in try/catch).

- [ ] **Step 1: Write the failing test** `tests/web/test_i18n_parity.py`

```python
import json

from tunihack_ti.settings import REPO_ROOT


def test_en_fr_same_keys():
    d = REPO_ROOT / "web" / "src" / "i18n"
    en = json.loads((d / "en.json").read_text(encoding="utf-8"))
    fr = json.loads((d / "fr.json").read_text(encoding="utf-8"))
    assert set(en) == set(fr)
    assert all(fr.values()), "empty French string"
```

- [ ] **Step 2: Run, expect FAIL** (file not found).
- [ ] **Step 3: Scaffold** — `npm create vite@6 web -- --template react-ts`, then `cd web && npm install`. Delete the template's demo assets and CSS content.
- [ ] **Step 4: `vite.config.ts`** — `server.proxy["/api"] = { target: "http://localhost:8000", rewrite: p => p.replace(/^\/api/, "") }`.
- [ ] **Step 5: i18n files** with keys `app.title`, `app.tagline`, `lang.toggle`, `profiles.heading`, `profiles.loading`, `profiles.error`. English tagline: "Threats to products like yours, ranked and explained." French: « Les menaces qui visent des produits comme les vôtres, classées et expliquées. »
- [ ] **Step 6: `App.tsx`** — header with `t("app.title")`, tagline, language toggle button; a list of profile names fetched from `/api/profiles`, with loading and error states from i18n. No other UI.
- [ ] **Step 7: Verify** — `uv run pytest tests/web -v` PASS; `cd web && npm run build` exits 0; with uvicorn running, `npm run dev` shows the three profile names and the toggle switches the header to French.
- [ ] **Step 8: Commit** — `git add web tests/web && git commit -m "feat(web): add bilingual react shell listing profiles"` (`node_modules` and `web/dist` are git-ignored).

---

### Task 6: Disclosure and bookkeeping

**Files:**
- Create: `docs/DISCLOSURE.md`
- Modify: `README.md` (run section, layout section), `docs/FEATURES.md`

- [ ] **Step 1: `docs/DISCLOSURE.md`** — the README's external table, plus columns *licence/terms* and *first used* (date), plus a "Development tools" section listing the AI coding assistant used to write code. Note at top: "Updated the moment a new model, API or dataset is used."
- [ ] **Step 2: README run section** — remove *planned* only from commands actually run in Tasks 1–5 (`uv sync`, the uvicorn line, `cd web && npm install && npm run dev`); keep it on `ingest`, `train`, `make evidence`. Replace layout *planned* with the real tree (including `store`). Link `docs/DISCLOSURE.md`.
- [ ] **Step 3: FEATURES.md** — F1 → 🟨 (presets done, matching not); F10b → 🟨 (shell + toggle).
- [ ] **Step 4: Verify** — `make check` green; `grep -n "planned" README.md` shows only the not-yet-run commands.
- [ ] **Step 5: Commit** — `git commit -m "docs: add disclosure and update run instructions and status"`. Then ask the user before merging to `main` or pushing.
