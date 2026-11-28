"""Point-in-time checks for E1: sources see only day-D data; KEV is the label, never an input."""

from datetime import date, timedelta

from eval_world import CONFIG, FLAWED, PUBLISHED, WINDOW, X, Y, Z, build_store, cve, evaluator

from tunihack_ti.evaluate.baselines import CvssBaseline
from tunihack_ti.evaluate.harness import positives_on
from tunihack_ti.store import Store
from tunihack_ti.store.schema import NvdCvssRecord

D = date(2025, 3, 1)


def test_label_is_after_d_and_within_90_days():
    kev = {
        "on-d": D,
        "next-day": D + timedelta(days=1),
        "day-90": D + timedelta(days=90),
        "day-91": D + timedelta(days=91),
    }
    assert positives_on(D, list(kev), kev, CONFIG.label_days) == {"next-day", "day-90"}


def test_sources_only_see_cves_public_and_not_in_kev_on_d():
    ev, proto = evaluator(build_store(), FLAWED)
    ev.run(WINDOW)
    seen = {day: set(ids) for ids, day in proto.calls}
    assert seen[D] == {X, Y, Z}
    assert seen[D + timedelta(days=1)] == {Y, Z}  # X entered KEV on 2 Mar: known, left out
    assert all(day >= PUBLISHED for day in seen)


def test_cvss_baseline_ignores_nvd_scores_published_after_d():
    s = Store.open()
    s.replace_cves([cve(X)])
    later = D + timedelta(days=3)
    s.replace_nvd_cvss(
        [NvdCvssRecord(cve_id=X, first_seen=later, cvss_score=9.8, cvss_version="3.1")]
    )
    baseline = CvssBaseline(s)
    before = baseline.score([X], D)[X]
    after = baseline.score([X], later)[X]
    assert (before.value, before.reasons[0].source) == (5.0, "CVE.org")
    assert (after.value, after.reasons[0].source) == (9.8, "NVD")


def test_cvss_baseline_unknown_before_publication():
    s = Store.open()
    s.replace_cves([cve(X)])
    assert CvssBaseline(s).score([X], PUBLISHED - timedelta(days=1))[X].value is None
