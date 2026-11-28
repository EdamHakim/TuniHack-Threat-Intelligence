from tunihack_ti.rank.families import FamilyMatcher, load_families
from tunihack_ti.rank.likelihood import make_likelihood
from tunihack_ti.rank.ranking import RankConfig, Ranker
from tunihack_ti.settings import Rank, Trends
from tunihack_ti.store import Store


def make_ranker(
    store: Store, settings: Rank, pool_days: int, trends: Trends | None = None
) -> Ranker:
    """A Ranker over `store`, wired from the `rank:` and `trends:` settings groups."""
    families = load_families(settings.families_path)
    matcher = FamilyMatcher(families, settings.fuzzy_max_edits, settings.fuzzy_min_len)
    # tests that omit trends keep the previous momentum=1.0 behaviour
    cfg = trends or Trends(
        history_days=90,
        alpha=0.2,
        drift=0.5,
        threshold=4.0,
        min_count=3,
        ewma_floor=0.5,
        momentum_bonus=1.0,
    )
    config = RankConfig(
        pool_days=pool_days,
        plugin_weight=settings.plugin_weight,
        trends=cfg,
        family_names=tuple(families),
        cache_size=settings.cache_size,
    )
    return Ranker(store, make_likelihood(settings.likelihood, store), matcher, config)
