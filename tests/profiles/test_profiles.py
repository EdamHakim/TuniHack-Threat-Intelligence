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
        "WordPress",
        "WooCommerce",
        "PHP",
        "MySQL",
        "Nginx",
        "Fortinet VPN",
        "Windows Server",
    ]
    assert fam("ai-startup") == ["Ollama", "vLLM", "LangChain", "Langflow", "ComfyUI"]
    assert fam("accounting-office") == [
        "Microsoft Exchange Server",
        "Windows Server",
        "Progress MOVEit Transfer",
        "Citrix NetScaler ADC",
        "Palo Alto PAN-OS",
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
