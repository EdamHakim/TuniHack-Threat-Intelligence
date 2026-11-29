from collections.abc import Iterator

import pytest

from tunihack_ti.api.main import app, get_ranker, reset_ranker
from tunihack_ti.rank import make_ranker
from tunihack_ti.settings import get_settings
from tunihack_ti.store import Store


@pytest.fixture(autouse=True)
def empty_ranker() -> Iterator[None]:
    """An empty in-memory store, never the ~30 s snapshot load; tests needing data override it."""
    s = get_settings()
    ranker = make_ranker(
        Store.open(), s.rank.model_copy(update={"likelihood": "epss"}), s.pool_days, s.trends
    )  # empty store
    reset_ranker()
    app.dependency_overrides[get_ranker] = lambda: ranker
    yield
    app.dependency_overrides.pop(get_ranker, None)
    reset_ranker()
