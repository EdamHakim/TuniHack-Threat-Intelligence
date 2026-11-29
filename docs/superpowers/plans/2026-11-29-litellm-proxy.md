# LiteLLM Proxy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The assistant talks only to a local LiteLLM proxy whose git-ignored config file holds the chosen provider, model and keys.

**Architecture:** A new optional `assistant.api_base` setting is passed to `litellm.completion`; the committed `settings.yaml` points it at `http://127.0.0.1:4000` and asks for the alias `litellm_proxy/assistant`. A `litellm[proxy]` server (optional dependency group) reads `config/litellm.yaml`, copied from a committed example, and maps `assistant` to the real provider. `LLM_API_KEY` in `.env` becomes the proxy master key. `api/main.py` needs no change.

**Tech Stack:** Python 3.12, uv, pydantic-settings, LiteLLM 1.111.1 (SDK already a dependency; `litellm[proxy]` new, optional), pytest.

**Spec:** `docs/superpowers/specs/2026-11-29-litellm-proxy-design.md`

## Global Constraints

- Real keys only in git-ignored files: `.env` and `config/litellm.yaml`.
- The proxy requires auth: `general_settings.master_key` in its config.
- `litellm[proxy]` lives in an optional dependency group named `proxy`; `uv sync` without it must still run the app.
- `assistant.api_base` is optional and defaults to none (direct provider calls still work).
- Proxy alias `assistant`; app model `litellm_proxy/assistant`; port 4000.
- No change to prompts, grounding, UI or ranking.
- Every change ships with tests under `tests/assistant/`; `make check` passes before each commit.
- Commits: `<type>(<scope>): <summary> (#14)`, no AI attribution trailers.

## Review Focus

1. Key set but proxy stopped: `/ask` answers its existing "not available" error, never a 500. Pinned by the dead-host test in Task 1 (now with an explicit dead `api_base`).
2. The test suite must never reach a proxy running on the developer's machine. Pinned in Task 1: the dead-host test overrides `api_base` to `http://127.0.0.1:9`.
3. Wrong or old master key: the proxy answers 401, which must surface as `AssistantError`, not a crash. Test added to Task 1.
4. `config/litellm.yaml` committed by accident. Pinned in Task 2 with a `git check-ignore` test.
5. `api_base` left out of the YAML: direct mode keeps working. Pinned in Task 1 by the default-is-None test.

---

### Task 1: `api_base` setting reaches the LiteLLM call

**Files:**
- Modify: `src/tunihack_ti/settings.py` (class `Assistant`, around line 105)
- Modify: `src/tunihack_ti/assistant/client.py:36-45`
- Test: `tests/assistant/test_litellm_client.py`

**Interfaces:**
- Produces: `Assistant.api_base: HttpUrl | None = None` (pydantic `HttpUrl`); `LiteLlmClient.complete` passes `api_base=str(s.api_base) if s.api_base else None`.

- [ ] **Step 1: Write the failing tests** in `tests/assistant/test_litellm_client.py`

```python
def test_api_base_reaches_the_call(monkeypatch):
    calls = stub(monkeypatch, "stop", "ok [CVE-1]")
    s = get_settings().assistant.model_copy(update={"api_base": HttpUrl("http://127.0.0.1:4000")})
    LiteLlmClient("k", s).complete("s", "u")
    assert calls[0]["api_base"].startswith("http://127.0.0.1:4000")


def test_api_base_defaults_to_none():
    s = Assistant.model_validate({**get_settings().assistant.model_dump(), "api_base": None})
    assert s.api_base is None


def test_rejected_proxy_key_is_wrapped(monkeypatch):
    def denied(**_: Any) -> Any:
        raise litellm.exceptions.AuthenticationError("bad key", llm_provider="litellm_proxy", model="m")

    monkeypatch.setattr(litellm, "completion", denied)
    with pytest.raises(AssistantError):
        client().complete("s", "u")
```

Also change `test_real_call_to_a_dead_host_is_wrapped` so its `model_copy` update adds `"api_base": HttpUrl("http://127.0.0.1:9")` (Review Focus 1 and 2).

- [ ] **Step 2: Run them to see the new ones fail**

Run: `uv run pytest tests/assistant/test_litellm_client.py -v`
Expected: `test_api_base_reaches_the_call` fails with `KeyError: 'api_base'`; `test_api_base_defaults_to_none` fails because the field does not exist.

- [ ] **Step 3: Add `api_base: HttpUrl | None = None` to `Assistant`, with a one-line comment (LiteLLM proxy URL; none means call the provider directly), and pass `api_base` in `LiteLlmClient.complete` as in Interfaces.**

- [ ] **Step 4: Run the tests and the full check**

Run: `uv run pytest tests/assistant -v`, then `make check`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/tunihack_ti/settings.py src/tunihack_ti/assistant/client.py tests/assistant/test_litellm_client.py
git commit -m "feat(assistant): let the llm client call a litellm proxy (#14)"
```

### Task 2: The proxy, its config file, and the app pointed at it

**Files:**
- Modify: `pyproject.toml` and `uv.lock` (via `uv add --group proxy "litellm[proxy]>=1.111.1"`; no hand edits)
- Create: `config/litellm.example.yaml`
- Modify: `.gitignore` (add `config/litellm.yaml` under `# secrets`)
- Modify: `config/settings.yaml:60-66` (`assistant.model: litellm_proxy/assistant`, new `api_base: http://127.0.0.1:4000`)
- Modify: `Makefile` (target `llm-proxy`, added to `.PHONY`)
- Modify: `README.md` (assistant setup paragraph, line ~222) and `docs/DISCLOSURE.md` (LiteLLM row, line ~41: proxy use; LLM row, line ~28: "via the local LiteLLM proxy")
- Modify (local, git-ignored): `.claude/launch.json`, new entry `llm-proxy`
- Test: `tests/assistant/test_litellm_proxy_config.py`

**Interfaces:**
- Consumes: `Assistant.api_base` from Task 1.
- Produces: the proxy contract the app relies on: alias `assistant`, port 4000, auth by master key.

`config/litellm.example.yaml` content (exact keys; values are placeholders):

```yaml
# Copy to config/litellm.yaml (git-ignored) and fill in. Switch provider by editing litellm_params only.
model_list:
  - model_name: assistant            # the app always asks for this name
    litellm_params:
      model: openai/gpt-5-mini       # any LiteLLM model string, e.g. anthropic/..., gemini/...
      api_key: sk-REPLACE-ME         # the provider's key
general_settings:
  master_key: sk-proxy-REPLACE-ME    # put the same value in .env as LLM_API_KEY
```

- [ ] **Step 1: Write the failing tests** in `tests/assistant/test_litellm_proxy_config.py`

```python
def test_example_exposes_the_assistant_alias_with_auth():
    cfg = yaml.safe_load((REPO_ROOT / "config/litellm.example.yaml").read_text("utf-8"))
    assert [m["model_name"] for m in cfg["model_list"]] == ["assistant"]
    assert cfg["general_settings"]["master_key"].startswith("sk-")


def test_app_asks_the_proxy_for_the_alias():
    s = get_settings().assistant
    assert s.model == "litellm_proxy/assistant"
    assert str(s.api_base).startswith("http://127.0.0.1:4000")


def test_real_proxy_config_is_git_ignored():
    r = subprocess.run(["git", "check-ignore", "-q", "config/litellm.yaml"], cwd=REPO_ROOT)
    assert r.returncode == 0
```

Import `REPO_ROOT` from `tunihack_ti.settings`; never `Path(__file__).parents[N]` in the test.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/assistant/test_litellm_proxy_config.py -v`
Expected: 3 failures (missing file, old model string, not ignored).

- [ ] **Step 3: Add the dependency group, the example file, the `.gitignore` line and the `settings.yaml` change.**

Run: `uv add --group proxy "litellm[proxy]>=1.111.1"`

- [ ] **Step 4: Add `make llm-proxy`** running `uv run --group proxy litellm --config config/litellm.yaml --port 4000`, and the same command as the `llm-proxy` entry in `.claude/launch.json` (`runtimeExecutable: uv`, port 4000).

- [ ] **Step 5: Run the tests and the full check**

Run: `uv run pytest tests/assistant -v`, then `make check`
Expected: all pass.

- [ ] **Step 6: Smoke-test the proxy boots** (needs no real key): copy the example to `config/litellm.yaml`, run `make llm-proxy` in the background, then `curl http://127.0.0.1:4000/health/liveliness`.
Expected: HTTP 200. Stop the proxy. Leave `config/litellm.yaml` in place for the user to fill in.

- [ ] **Step 7: Update README and DISCLOSURE** with the setup: copy the example, fill provider and keys, put the master key in `.env` as `LLM_API_KEY`, run `make llm-proxy`, restart the API, check `GET /ask/status` is `{"enabled": true}`.

- [ ] **Step 8: Commit**

```bash
git add pyproject.toml uv.lock config/litellm.example.yaml .gitignore config/settings.yaml Makefile README.md docs/DISCLOSURE.md tests/assistant/test_litellm_proxy_config.py
git commit -m "feat(assistant): run the llm through a local litellm proxy (#14)"
```

### Task 3: End-to-end check with the user's real key

- [ ] **Step 1:** The user fills `config/litellm.yaml` (provider, model, key, master key) and sets `LLM_API_KEY` in `.env` to the master key.
- [ ] **Step 2:** Start `llm-proxy`, restart `api`, open the app: `GET /ask/status` returns `{"enabled": true}`; ask one question in the assistant panel and click "Write AI summary" on one story. Both answer with citations.
- [ ] **Step 3:** If the provider is not OpenAI, update the LLM row in `docs/DISCLOSURE.md` and the README tools table to the chosen provider and model, and commit `docs: disclose the chosen llm provider (#14)`.
