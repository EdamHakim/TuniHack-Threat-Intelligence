"""FastAPI app serving the DESIGN §5 contract: /rank, /stories, /trends, /graph, /replay and
/evaluation are live over the snapshot; /ask is a stub until F10.
"""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query

from tunihack_ti.api.evaluation import evaluation_view
from tunihack_ti.api.schemas import (
    AskRequest,
    AskResponse,
    EvaluationResponse,
    GlobalRankResponse,
    GraphResponse,
    RankResponse,
    ReplayResponse,
    StoryDetail,
    TrendsResponse,
)
from tunihack_ti.correlate import StoryNotFoundError
from tunihack_ti.evaluate.baselines import CvssBaseline
from tunihack_ti.evaluate.replay import FILE_NAME, GLOBAL, ReplayFile
from tunihack_ti.profiles import Profile, load_profiles
from tunihack_ti.rank import Ranker, known_family_names, make_ranker
from tunihack_ti.settings import Settings, get_settings
from tunihack_ti.store import Store


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # load the snapshot (~30 s) before serving, so no request waits on it
    get_ranker()
    yield
    reset_ranker()


app = FastAPI(title="RASSAD", lifespan=lifespan)

# shortcut: in-memory, lost on restart and per worker; Postgres once multi-user (DESIGN §3)
PROFILES: dict[str, Profile] = load_profiles()
FAMILIES: frozenset[str] = known_family_names(get_settings().rank.families_path)


def not_future(day: date, field: str) -> date:
    if day > date.today():
        raise HTTPException(422, f"{field} is in the future")
    return day


def as_of_date(as_of: date) -> date:
    return not_future(as_of, "as_of")


def known_profile(profile: str | None = None) -> str | None:
    if profile is not None and profile not in PROFILES:
        raise HTTPException(404, f"unknown profile: {profile}")
    return profile


_ranker: Ranker | None = None
_ranker_lock = Lock()


def get_ranker() -> Ranker:
    """The one Ranker, over the committed snapshot; loaded at startup, or on first use in tests."""
    global _ranker
    with _ranker_lock:
        if _ranker is None:
            s = get_settings()
            _ranker = make_ranker(
                Store.from_snapshot(s.snapshot_dir), s.rank, s.pool_days, s.trends
            )
        return _ranker


def reset_ranker() -> None:
    """Drop the Ranker and cached rankings (tests, shutdown)."""
    global _ranker
    with _ranker_lock:
        _ranker = None
        cached_global_rank.cache_clear()
        cached_profile_rank.cache_clear()
        cached_cvss_rank.cache_clear()
        cached_trends.cache_clear()
        cached_graph.cache_clear()


# shortcut: per-worker in-memory cache, lost on restart; F8 precomputes the test-window days.
# Profile ids are stable (POST refuses an existing id), so the id is a safe cache key.
@lru_cache(maxsize=get_settings().rank.cache_size)
def cached_global_rank(ranker: Ranker, as_of: date, k: int) -> GlobalRankResponse:
    return ranker.rank_global(as_of, k)


@lru_cache(maxsize=get_settings().rank.cache_size)
def cached_profile_rank(ranker: Ranker, profile_id: str, as_of: date, k: int) -> RankResponse:
    return ranker.rank_profile(PROFILES[profile_id], as_of, k)


@lru_cache(maxsize=get_settings().rank.cache_size)
def cached_cvss_rank(
    ranker: Ranker, profile_id: str | None, as_of: date, k: int
) -> GlobalRankResponse:
    return ranker.rank_by(CvssBaseline(ranker.store), as_of, k, _profile(profile_id))


@lru_cache(maxsize=get_settings().rank.cache_size)
def cached_graph(ranker: Ranker, as_of: date, k: int, profile_id: str | None) -> GraphResponse:
    return ranker.graph(as_of, k, _profile(profile_id))


@lru_cache(maxsize=get_settings().rank.cache_size)
def cached_trends(ranker: Ranker, as_of: date, profile_id: str | None) -> TrendsResponse:
    return TrendsResponse(as_of=as_of, alarms=ranker.trends(as_of, _profile(profile_id)))


def _profile(profile: str | None) -> Profile | None:
    return PROFILES[profile] if profile else None


AsOf = Annotated[date, Depends(as_of_date)]
ProfileId = Annotated[str | None, Depends(known_profile)]
RankerDep = Annotated[Ranker, Depends(get_ranker)]


@app.get("/profiles")
def list_profiles() -> list[Profile]:
    return list(PROFILES.values())


@app.get("/families")
def list_families() -> list[str]:
    """Sorted product-family vocabulary from the frozen families.yaml (F1)."""
    return sorted(FAMILIES)


@app.post("/profiles")
def create_profile(profile: Profile) -> Profile:
    if profile.id in PROFILES:
        raise HTTPException(409, f"profile already exists: {profile.id}")
    # reject names outside families.yaml so a typo cannot silently match nothing (#25)
    unknown = sorted({a.family for a in profile.assets if a.family not in FAMILIES})
    if unknown:
        raise HTTPException(422, f"unknown product families: {', '.join(unknown)}")
    PROFILES[profile.id] = profile
    return profile


@app.get("/rank", response_model=RankResponse | GlobalRankResponse)
def rank(
    as_of: AsOf,
    profile: ProfileId,
    settings: Annotated[Settings, Depends(get_settings)],
    ranker: RankerDep,
    k: Annotated[int | None, Query(ge=1, le=100)] = None,
    baseline: Literal["cvss"] | None = None,
) -> RankResponse | GlobalRankResponse:
    # default K comes from settings.yaml so the API and the evaluation never diverge (#23)
    k = settings.k if k is None else k
    if baseline == "cvss":
        # E1's CVSS baseline (NVD today, else the CNA score) over the same pool
        return cached_cvss_rank(ranker, profile, as_of, k)
    if profile is None:
        return cached_global_rank(ranker, as_of, k)
    return cached_profile_rank(ranker, profile, as_of, k)


@app.get("/stories/{story_id}")
def story(story_id: str, as_of: AsOf, ranker: RankerDep) -> StoryDetail:
    try:
        return ranker.story(story_id, as_of)
    except StoryNotFoundError as e:
        raise HTTPException(404, f"unknown story: {story_id}") from e


@app.get("/trends")
def trends(as_of: AsOf, profile: ProfileId, ranker: RankerDep) -> TrendsResponse:
    return cached_trends(ranker, as_of, profile)


@app.get("/graph")
def graph(
    as_of: AsOf,
    profile: ProfileId,
    ranker: RankerDep,
    settings: Annotated[Settings, Depends(get_settings)],
) -> GraphResponse:
    return cached_graph(ranker, as_of, settings.k, profile)


@app.get("/replay/events")
def replay_events(
    profile: ProfileId,
    from_: Annotated[date, Query(alias="from")],
    to: date,
    settings: Annotated[Settings, Depends(get_settings)],
) -> ReplayResponse:
    """Precomputed by `python -m tunihack_ti.evaluate.replay` (about 1 s per ranked day).
    Empty, never synthetic, before that runs or for a profile it did not cover (What-if)."""
    not_future(from_, "from")
    not_future(to, "to")
    if from_ > to:
        raise HTTPException(422, "from is after to")
    path = settings.evaluate.out_dir / FILE_NAME
    if not path.exists():
        return ReplayResponse(events=[])
    events = load_replay(path).events.get(profile or GLOBAL, [])
    return ReplayResponse(events=[e for e in events if from_ <= e.kev_date <= to])


@lru_cache(maxsize=1)
def load_replay(path: Path) -> ReplayFile:
    return ReplayFile.model_validate_json(path.read_text("utf-8"))


@app.get("/evaluation")
def evaluation(settings: Annotated[Settings, Depends(get_settings)]) -> EvaluationResponse:
    """E1 evidence from `make evidence`: the test window once it is scored, else validation;
    empty until either file exists (never synthetic)."""
    for window in ("test", "validate"):
        path = settings.evaluate.out_dir / f"evidence-{window}.json"
        if path.exists():
            return evaluation_view(json.loads(path.read_text("utf-8")))
    return EvaluationResponse(metrics={}, misses=[])


@app.post("/ask")
def ask(req: AskRequest, settings: Annotated[Settings, Depends(get_settings)]) -> AskResponse:
    # body fields, so the query dependencies can't run on them; same checks, same errors (#24)
    as_of_date(req.as_of)
    known_profile(req.profile)
    if settings.anthropic_api_key is None:
        raise HTTPException(503, "assistant disabled: no LLM key set")
    # shortcut: empty stub, replaced by F10
    raise HTTPException(501, "assistant not implemented yet")
