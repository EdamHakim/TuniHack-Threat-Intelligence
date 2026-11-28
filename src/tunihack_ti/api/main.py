"""FastAPI app serving the DESIGN §5 contract. Data-backed endpoints are stubs for now."""

from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query

from tunihack_ti.api import synthetic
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
from tunihack_ti.profiles import Profile, load_profiles
from tunihack_ti.settings import Settings, get_settings

app = FastAPI(title="RASSAD")

# shortcut: in-memory, lost on restart and per worker; Postgres once multi-user (DESIGN §3)
PROFILES: dict[str, Profile] = load_profiles()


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


def _profile(profile: str | None) -> Profile | None:
    return PROFILES[profile] if profile else None


AsOf = Annotated[date, Depends(as_of_date)]
ProfileId = Annotated[str | None, Depends(known_profile)]


@app.get("/profiles")
def list_profiles() -> list[Profile]:
    return list(PROFILES.values())


@app.post("/profiles")
def create_profile(profile: Profile) -> Profile:
    if profile.id in PROFILES:
        raise HTTPException(409, f"profile already exists: {profile.id}")
    PROFILES[profile.id] = profile
    return profile


@app.get("/rank", response_model=RankResponse | GlobalRankResponse)
def rank(
    as_of: AsOf,
    profile: ProfileId,
    settings: Annotated[Settings, Depends(get_settings)],
    k: Annotated[int | None, Query(ge=1, le=100)] = None,
    baseline: Literal["cvss"] | None = None,
) -> RankResponse | GlobalRankResponse:
    # default K comes from settings.yaml so the API and the evaluation never diverge (#23)
    k = settings.k if k is None else k
    # shortcut: SYNTHETIC fixture, replaced by F5
    return synthetic.rank(as_of, k, _profile(profile), baseline)


@app.get("/stories/{story_id}")
def story(story_id: str, as_of: AsOf) -> StoryDetail:
    # shortcut: SYNTHETIC fixture, replaced by F3
    found = synthetic.story(story_id, as_of)
    if found is None:
        raise HTTPException(404, f"unknown story: {story_id}")
    return found


@app.get("/trends")
def trends(as_of: AsOf, profile: ProfileId) -> TrendsResponse:
    # shortcut: SYNTHETIC generator, replaced by F7
    return TrendsResponse(as_of=as_of, alarms=synthetic.trends(as_of, _profile(profile)))


@app.get("/graph")
def graph(
    as_of: AsOf, profile: ProfileId, settings: Annotated[Settings, Depends(get_settings)]
) -> GraphResponse:
    # shortcut: SYNTHETIC generator, replaced by F9's backend
    return synthetic.graph(as_of, settings.k, _profile(profile))


@app.get("/replay/events")
def replay_events(
    profile: ProfileId,
    from_: Annotated[date, Query(alias="from")],
    to: date,
    settings: Annotated[Settings, Depends(get_settings)],
) -> ReplayResponse:
    not_future(from_, "from")
    not_future(to, "to")
    if from_ > to:
        raise HTTPException(422, "from is after to")
    # shortcut: SYNTHETIC generator, replaced by F8's backend
    return ReplayResponse(events=synthetic.replay(from_, to, settings.k, _profile(profile)))


@app.get("/evaluation")
def evaluation() -> EvaluationResponse:
    # shortcut: empty stub, replaced by E1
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
