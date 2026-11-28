from tunihack_ti.rank.families import FamilyMatcher, load_families
from tunihack_ti.rank.likelihood import make_likelihood
from tunihack_ti.rank.ranking import RankConfig, Ranker
from tunihack_ti.settings import Rank, Trends
from tunihack_ti.store import Store


def make_ranker(store: Store, settings: Rank, pool_days: int, trends: Trends) -> Ranker:
    """A Ranker over `store`, wired from the `rank:` and `trends:` settings groups."""
    families = load_families(settings.families_path)
    matcher = FamilyMatcher(families, settings.fuzzy_max_edits, settings.fuzzy_min_len)
    config = RankConfig(
        pool_days=pool_days,
        plugin_weight=settings.plugin_weight,
        trends=trends,
        family_names=tuple(families),
        cache_size=settings.cache_size,
    )
    return Ranker(store, make_likelihood(settings.likelihood, store), matcher, config)
