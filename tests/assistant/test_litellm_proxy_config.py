"""The local LiteLLM proxy contract: alias `assistant`, port 4000, auth, keys never committed."""

import subprocess

import yaml

from tunihack_ti.settings import REPO_ROOT, get_settings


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


def test_proxy_binds_to_localhost_only():
    # litellm defaults to 0.0.0.0, which exposes the provider key to the venue LAN
    recipe = (REPO_ROOT / "Makefile").read_text("utf-8").split("llm-proxy:\n\t", 1)[1]
    assert "--host 127.0.0.1" in recipe.splitlines()[0]
