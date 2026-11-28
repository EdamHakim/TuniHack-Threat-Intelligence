import pytest
from rank_world import build_ranker, build_store

from tunihack_ti.rank.ranking import Ranker
from tunihack_ti.store import Store


@pytest.fixture
def store(tmp_path) -> Store:
    return build_store(tmp_path)


@pytest.fixture
def ranker(store) -> Ranker:
    return build_ranker(store)
