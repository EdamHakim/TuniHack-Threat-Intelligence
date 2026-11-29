"""Pool rows to a numeric feature matrix (F4). Reads only point-in-time pool columns."""

import re
from collections.abc import Sequence

import pandas as pd

AI_KEYWORDS: tuple[str, ...] = (
    "ollama", "vllm", "langchain", "langflow", "comfyui", "mlflow", "gradio", "llama",
    "hugging face", "huggingface", "transformers", "openai", "anthropic", "mcp",
    "model context protocol", "litellm", "open webui", "open-webui", "anything-llm", "dify",
    "flowise", "lobe chat", "bentoml", "kubeflow", "text-generation-webui",
)  # fmt: skip
NUMERIC: tuple[str, ...] = (
    "epss_percentile", "epss_trend", "epss_max", "epss_model", "cvss",
    "poc_count", "advisory_count", "vendor_kev_count", "age_days", "ai_stack",
)  # fmt: skip
MONOTONE: frozenset[str] = frozenset(
    {"epss_percentile", "epss_max", "poc_count", "advisory_count", "vendor_kev_count"}
)
_NEVER_NULL = {"ai_stack", "poc_count", "advisory_count", "vendor_kev_count", "age_days"}
_AI_RE = re.compile(r"\b(?:" + "|".join(re.escape(k) for k in AI_KEYWORDS) + r")\b", re.I)


def is_ai_stack(vendors: Sequence[str], products: Sequence[str]) -> bool:
    return _AI_RE.search(" ".join([*vendors, *products])) is not None


def top_cwes(pool: pd.DataFrame, n: int) -> list[str]:
    counts = pool["cwe"].dropna().value_counts()
    return sorted(counts.index, key=lambda c: (-counts[c], c))[:n]


def _items(v) -> list[str]:
    return [] if v is None else [str(x) for x in v]  # list, ndarray or None


def build_matrix(pool: pd.DataFrame, cwes: Sequence[str], *, impute: bool) -> pd.DataFrame:
    X = pd.DataFrame(index=pool.index)
    ai = [
        is_ai_stack(_items(v), _items(p))
        for v, p in zip(pool["vendors"], pool["products"], strict=True)
    ]
    for c in NUMERIC:
        X[c] = pd.Series(ai, index=pool.index) if c == "ai_stack" else pool[c]
        X[c] = X[c].astype(float)
    if impute:
        for c in NUMERIC:
            if c not in _NEVER_NULL:
                X[f"{c}_missing"] = X[c].isna().astype(float)
                X[c] = X[c].fillna(0.0)
    for w in cwes:
        X[f"cwe={w}"] = (pool["cwe"] == w).astype(float)
    X["cwe=other"] = (pool["cwe"].notna() & ~pool["cwe"].isin(list(cwes))).astype(float)
    X["cwe=missing"] = pool["cwe"].isna().astype(float)
    return X
