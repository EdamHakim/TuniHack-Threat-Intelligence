# LiteLLM proxy for the assistant: design (short)

Issue: #14 (F10).

## Intent

Choose the LLM provider and type its keys in one file, and have the app talk only to a local LiteLLM proxy. Switching provider is a one-file edit; real provider keys never reach the app.

## Goals

- `config/litellm.yaml` (git-ignored, copied from a committed `config/litellm.example.yaml`): the proxy's model list and provider keys, plus the proxy's own master key.
- A local proxy: `uv run litellm --config config/litellm.yaml --port 4000`, started by `make llm-proxy` and a `.claude/launch.json` entry.
- The app calls the proxy: new optional `assistant.api_base` in `config/settings.yaml` (`http://127.0.0.1:4000`); `assistant.model` becomes `litellm_proxy/assistant`; `LLM_API_KEY` in `.env` holds the proxy master key.

## Non-goals

- No change to grounding, prompts, the UI, or the ranking. The LLM still never ranks.
- No Docker and no hosted proxy.

## Anti-goals

- Real keys in any committed file.
- The app breaking when the proxy or key is missing: `/ask/status` must still report disabled and the panel stay hidden; a stopped proxy must give the existing "not available" error, not a crash.

## Constraints

- Secrets only in git-ignored files (`.env`, `config/litellm.yaml`); `.gitignore` gets the new file.
- The proxy needs auth: `general_settings.master_key` in the config.
- `litellm[proxy]` goes in an optional dependency group, so the app installs without it.
- `api_base` is optional (default none), so direct provider use keeps working.
- The new external model or provider is disclosed in `docs/DISCLOSURE.md` and the README table.
- Tests: settings accept and default `api_base`; the client passes it to `litellm.completion`.

## Approaches

- **(a) Git-ignored `config/litellm.yaml` with keys typed in, plus a committed example.** Chosen by the user: one file holds the providers and the keys, like `.env.example` today.
- (b) Committed config with `os.environ/...` references and keys in `.env`. Not chosen: two files to edit.

## Decided

- Proxy model alias `assistant`; the app always asks for `litellm_proxy/assistant`.
- Port 4000; master key in the proxy config; app key = master key.

## Left to the builder

- The exact dependency-group name and whether `uv run --group proxy` or `uv sync --group proxy` is documented.
- README wording for the setup steps.
