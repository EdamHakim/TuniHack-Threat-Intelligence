"""GET /trends serves real F7 alarms (not the synthetic stub)."""

from datetime import date

from fastapi.testclient import TestClient

from tunihack_ti.api.main import app, get_ranker, reset_ranker
from tunihack_ti.settings import get_settings

D = date(2025, 4, 15)


def test_trends_contract_shape():
    reset_ranker()
    # empty in-memory ranker via dependency override keeps the test offline and fast
    from tunihack_ti.rank import make_ranker
    from tunihack_ti.store import Store

    s = get_settings()
    ranker = make_ranker(
        Store.open(), s.rank.model_copy(update={"likelihood": "epss"}), s.pool_days, s.trends
    )
    app.dependency_overrides[get_ranker] = lambda: ranker
    try:
        r = TestClient(app).get("/trends", params={"as_of": D.isoformat()})
    finally:
        app.dependency_overrides.pop(get_ranker, None)
        reset_ranker()
    assert r.status_code == 200
    body = r.json()
    assert body["as_of"] == D.isoformat()
    assert isinstance(body["alarms"], list)
    for alarm in body["alarms"]:
        assert set(alarm) == {"key", "kind", "since", "statistic"}
        assert alarm["kind"] in {"family", "cwe"}
