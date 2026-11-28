import numpy as np
import pandas as pd

from tunihack_ti.model.features import NUMERIC, build_matrix, is_ai_stack, top_cwes


def _pool(**over):
    base = {
        "epss_percentile": [0.5, 0.1, 0.2],
        "epss_trend": [0.0, 0.1, None],
        "epss_max": [0.5, 0.1, 0.2],
        "epss_model": [4, 4, 3],
        "cvss": [None, 7.5, 9.8],
        "poc_count": [0, 1, 2],
        "advisory_count": [0, 0, 1],
        "vendor_kev_count": [0, 3, 1],
        "age_days": [1, 2, 3],
        "vendors": [["ollama"], np.array(["acme"]), None],
        "products": [[], np.array(["x"]), None],
        "cwe": ["CWE-79", "CWE-1", None],
    }
    return pd.DataFrame({**base, **over})


def test_ai_stack_matches_words_not_substrings():
    assert is_ai_stack(["ollama"], []) and not is_ai_stack(["Microsoft"], ["Excel"])
    assert not is_ai_stack(["acme"], ["mcpanel"])


def test_build_matrix_impute_adds_missing_flags():
    X = build_matrix(_pool(), ["CWE-79"], impute=True)
    assert X.loc[0, "cvss"] == 0 and X.loc[0, "cvss_missing"] == 1 and "cwe=missing" in X
    assert X["cvss_missing"].tolist() == [1, 0, 0]
    assert "poc_count_missing" not in X and "ai_stack_missing" not in X
    assert X["ai_stack"].tolist() == [1, 0, 0]
    assert list(X.columns[: len(NUMERIC)]) == list(NUMERIC)
    assert list(X.columns[-3:]) == ["cwe=CWE-79", "cwe=other", "cwe=missing"]
    assert X["cwe=other"].tolist() == [0, 1, 0] and X["cwe=missing"].tolist() == [0, 0, 1]
    assert not X.isna().any().any()


def test_build_matrix_keeps_nan_for_trees():
    X = build_matrix(_pool(), [], impute=False)
    assert X["cvss"].isna().iloc[0]
    assert not any(c.endswith("_missing") and c != "cwe=missing" for c in X.columns)


def test_top_cwes_by_count_then_name():
    df = pd.DataFrame({"cwe": ["B", "A", "B", "A", "C", None]})
    assert top_cwes(df, 2) == ["A", "B"]
