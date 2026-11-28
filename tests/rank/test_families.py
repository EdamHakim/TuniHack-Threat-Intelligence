"""F5: CVEs match a profile's product families through the frozen alias file."""

import pytest
from pydantic import ValidationError

from tunihack_ti.profiles import load_profiles
from tunihack_ti.rank.families import FamilyMatcher, load_families
from tunihack_ti.rank.schema import Match, Rule
from tunihack_ti.settings import get_settings


@pytest.fixture(scope="module")
def matcher() -> FamilyMatcher:
    s = get_settings().rank
    return FamilyMatcher(load_families(s.families_path), s.fuzzy_max_edits, s.fuzzy_min_len)


def one(matcher: FamilyMatcher, family: str, vendor: str, product: str) -> list[Match]:
    return matcher.match([vendor], [product], [family])


def test_every_preset_family_has_an_alias():
    families = load_families(get_settings().rank.families_path)
    wanted = {a.family for p in load_profiles().values() for a in p.assets}
    assert wanted <= set(families)
    assert len(families) == 16


def test_windows_server_matches_any_version(matcher):
    product = "Windows Server 2022, 23H2 Edition (Server Core installation)"
    assert one(matcher, "Windows Server", "Microsoft", product) == [
        Match(family="Windows Server", plugin=False)
    ]


def test_wordpress_core_vs_plugin(matcher):
    assert one(matcher, "WordPress", "WordPress", "WordPress") == [
        Match(family="WordPress", plugin=False)
    ]
    plugin = "LearnPress – WordPress LMS Plugin for Create and Sell Online Courses"
    assert one(matcher, "WordPress", "thimpress", plugin) == [
        Match(family="WordPress", plugin=True)
    ]


def test_fuzzy_catches_cna_typo(matcher):
    # the product has the typo, so plain "contains" fails and only the fuzzy fallback matches
    assert one(matcher, "Citrix NetScaler ADC", "Cloud Software Group", "NetSclaer ADC") == [
        Match(family="Citrix NetScaler ADC", plugin=False)
    ]
    assert one(matcher, "Windows Server", "Microsfot", "Windows Server 2019") == [
        Match(family="Windows Server", plugin=False)
    ]


def test_fuzzy_rejects_lookalike_names(matcher):
    assert one(matcher, "Citrix NetScaler ADC", "NetScaler", "NetScaler Console") == []
    assert one(matcher, "Citrix NetScaler ADC", "Netgear", "Nighthawk") == []
    assert one(matcher, "ComfyUI", "anonymous", "image tool") == []
    # real snapshot names that a similarity ratio >= 85 let through
    assert one(matcher, "Fortinet VPN", "Fortinet", "FortiDDoS") == []
    for shop in ["osCommerce", "orocommerce", "BootCommerce"]:
        assert one(matcher, "WooCommerce", "Acme", shop) == []


def test_php_apps_are_not_php(matcher):
    assert one(matcher, "PHP", "PHPGurukul", "Online Shopping Portal") == []
    assert one(matcher, "PHP", "PHP Group", "PHP") == [Match(family="PHP", plugin=False)]


def test_fortinet_vpn_is_fortios_not_fortianalyzer(matcher):
    assert one(matcher, "Fortinet VPN", "Fortinet", "FortiOS") == [
        Match(family="Fortinet VPN", plugin=False)
    ]
    assert one(matcher, "Fortinet VPN", "Fortinet", "FortiAnalyzer") == []


def test_unknown_family_matches_nothing(matcher):
    assert matcher.match(["Microsoft"], ["Windows Server 2019"], ["Made Up"]) == []


def test_rule_needs_vendor_or_product():
    with pytest.raises(ValidationError):
        Rule()
