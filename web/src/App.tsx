import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react'
import {
  cveAsStory,
  cveOf,
  getJson,
  isAi,
  isSynthetic,
  postJson,
  storyOf,
  WHATIF,
  type Asset,
  type Criticality,
  type GlobalRankResponse,
  type GraphResponse,
  type Profile,
  type RankResponse,
  type ReplayEvent,
  type ReplayResponse,
  type StoryDetail,
  type StorySummary,
  type TrendAlarm,
  type TrendsResponse,
} from './api'
import { addDays, day, fill } from './format'
import { useT } from './i18n'
import Logo from './Logo'
import Mascot from './Mascot'
import RankList from './RankList'
import StoryPanel from './StoryPanel'
import TimeMachine, { TEST_FROM, TEST_TO } from './TimeMachine'
import TrendStrip from './TrendStrip'
import WhatIf from './WhatIf'

const ThreatMap = lazy(() => import('./ThreatMap')) // the graph library only loads with the map

const LABEL_DAYS = 90 // frozen label window (AGENTS.md), used only for the hindsight marks
const GLOBAL = ''
const NONE: StorySummary[] = []

type Rank = { mine: StorySummary[]; watch: StorySummary[] }
type Load<T> = T | 'loading' | 'error'

function readHash() {
  const p = new URLSearchParams(location.hash.slice(1))
  const asof = p.get('asof') ?? ''
  const valid = /^\d{4}-\d{2}-\d{2}$/.test(asof) && asof >= TEST_FROM && asof <= TEST_TO
  return { profile: p.get('profile'), story: p.get('story'), asOf: valid ? asof : TEST_FROM }
}

export default function App() {
  const { t, lang, setLang } = useT()
  const [profiles, setProfiles] = useState<Load<Profile[]>>('loading')
  const [profileId, setProfileId] = useState<string | null>(() => readHash().profile)
  const [rank, setRank] = useState<Load<Rank>>('loading')
  const [tab, setTab] = useState<'mine' | 'watch'>('mine')
  const [selected, setSelected] = useState<string | null>(() => readHash().story)
  const [open, setOpen] = useState(false)
  const [detail, setDetail] = useState<Load<StoryDetail> | 'none'>('none')
  const [retry, setRetry] = useState(0)
  const [asOf, setAsOf] = useState(() => readHash().asOf)
  const [playing, setPlaying] = useState(false)
  const [events, setEvents] = useState<Load<ReplayEvent[]>>('loading')
  const [compare, setCompare] = useState(false)
  const [showMisses, setShowMisses] = useState(false)
  const [baseline, setBaseline] = useState<Load<StorySummary[]>>('loading')
  const [aiOnly, setAiOnly] = useState(false)
  const [trends, setTrends] = useState<Load<TrendAlarm[]>>('loading')
  const [view, setView] = useState<'list' | 'map'>('list')
  const [graph, setGraph] = useState<Load<GraphResponse>>('loading')
  const [editing, setEditing] = useState(false)
  const [whatif, setWhatif] = useState<{ base: string; assets: Asset[] } | null>(null)
  const [whatifFailed, setWhatifFailed] = useState(false)
  const [watchman, setWatchmanState] = useState(() => {
    try {
      return localStorage.getItem('rassad.watchman') !== 'off'
    } catch {
      return true
    }
  })
  const setWatchman = (on: boolean) => {
    setWatchmanState(on)
    try {
      localStorage.setItem('rassad.watchman', on ? 'on' : 'off')
    } catch {
      // storage blocked: the choice lasts for this visit only
    }
  }

  useEffect(() => {
    getJson<Profile[]>('/profiles')
      .then((ps) => {
        setProfiles(ps)
        setProfileId((cur) => (cur !== null && (cur === GLOBAL || ps.some((p) => p.id === cur)) ? cur : (ps[0]?.id ?? GLOBAL)))
      })
      .catch(() => setProfiles('error'))
  }, [retry])

  useEffect(() => {
    if (profileId === null) return
    const ctl = new AbortController()
    // keep the previous day on screen while the next one loads, so playback does not flicker
    setRank((r) => (typeof r === 'object' ? r : 'loading'))
    const q = new URLSearchParams({ as_of: asOf, ...(profileId ? { profile: profileId } : {}) })
    getJson<RankResponse | GlobalRankResponse>(`/rank?${q}`, ctl.signal)
      .then((r) =>
        setRank('cves' in r ? { mine: r.cves.map(cveAsStory), watch: [] } : { mine: r.stories, watch: r.global_watch }),
      )
      .catch(() => {
        if (!ctl.signal.aborted) setRank('error')
      })
    return () => ctl.abort()
  }, [profileId, asOf, retry])

  useEffect(() => {
    if (profileId === null) return
    const ctl = new AbortController()
    setEvents('loading')
    const q = new URLSearchParams({ from: TEST_FROM, to: TEST_TO, ...(profileId ? { profile: profileId } : {}) })
    getJson<ReplayResponse>(`/replay/events?${q}`, ctl.signal)
      .then((r) => setEvents(r.events))
      .catch(() => !ctl.signal.aborted && setEvents('error'))
    return () => ctl.abort()
  }, [profileId, retry])

  useEffect(() => {
    if (!compare || profileId === null) return
    const ctl = new AbortController()
    setBaseline((b) => (typeof b === 'object' ? b : 'loading'))
    const q = new URLSearchParams({ as_of: asOf, baseline: 'cvss', ...(profileId ? { profile: profileId } : {}) })
    getJson<GlobalRankResponse>(`/rank?${q}`, ctl.signal)
      .then((r) => setBaseline(r.cves.map(cveAsStory)))
      .catch(() => !ctl.signal.aborted && setBaseline('error'))
    return () => ctl.abort()
  }, [compare, profileId, asOf, retry])

  useEffect(() => {
    if (profileId === null) return
    const ctl = new AbortController()
    const q = new URLSearchParams({ as_of: asOf, ...(profileId ? { profile: profileId } : {}) })
    getJson<TrendsResponse>(`/trends?${q}`, ctl.signal)
      .then((r) => setTrends(r.alarms))
      .catch(() => !ctl.signal.aborted && setTrends('error'))
    return () => ctl.abort()
  }, [profileId, asOf, retry])

  useEffect(() => {
    if (view !== 'map' || profileId === null) return
    const ctl = new AbortController()
    setGraph((g) => (typeof g === 'object' ? g : 'loading'))
    const q = new URLSearchParams({ as_of: asOf, ...(profileId ? { profile: profileId } : {}) })
    getJson<GraphResponse>(`/graph?${q}`, ctl.signal)
      .then(setGraph)
      .catch(() => !ctl.signal.aborted && setGraph('error'))
    return () => ctl.abort()
  }, [view, profileId, asOf, retry])

  // every edit becomes a throwaway profile, so the ranking re-scores through the same /rank call
  // shortcut: each edit adds one in-memory profile on the server; fine for a demo, prune once profiles persist
  useEffect(() => {
    if (!whatif) return
    const id = setTimeout(() => {
      const p: Profile = { id: `${WHATIF}${crypto.randomUUID().slice(0, 8)}`, name: 'What-if', assets: whatif.assets }
      postJson<Profile>('/profiles', p)
        .then((made) => {
          setWhatifFailed(false)
          setProfiles((ps) => (typeof ps === 'object' ? [...ps, made] : ps))
          setProfileId(made.id)
        })
        .catch(() => setWhatifFailed(true))
    }, 250)
    return () => clearTimeout(id)
  }, [whatif])

  // hindsight only: which CVEs CISA confirmed in the label window after this day
  const laterCves = useMemo(() => {
    const end = addDays(asOf, LABEL_DAYS)
    return new Set(typeof events === 'object' ? events.filter((e) => e.kev_date > asOf && e.kev_date <= end).map((e) => e.cve_id) : [])
  }, [events, asOf])
  const laterIn = (list: StorySummary[]) => new Set(list.filter((r) => laterCves.has(cveOf(r.id))).map((r) => r.id))

  const pick = useCallback((list: StorySummary[]) => (aiOnly ? list.filter(isAi) : list), [aiOnly])
  const rows = useMemo(() => (typeof rank === 'object' ? pick(tab === 'mine' ? rank.mine : rank.watch) : NONE), [rank, tab, pick])
  const allRows = typeof rank === 'object' ? [...rank.mine, ...rank.watch] : NONE
  const story = rows.find((r) => r.id === selected) ?? null

  // keep a valid selection: the hash one if it is in this list, otherwise the top story
  useEffect(() => {
    if (typeof rank === 'object' && !rows.some((r) => r.id === selected)) setSelected(rows[0]?.id ?? null)
  }, [rank, rows, selected])

  useEffect(() => {
    if (profileId === null) return
    const p = new URLSearchParams({ profile: profileId, asof: asOf, ...(selected ? { story: selected } : {}) })
    history.replaceState(null, '', `#${p}`)
  }, [profileId, selected, asOf])

  // the global ranking is CVE-level: those rows have no story yet
  const hasStory = story !== null && profileId !== GLOBAL
  useEffect(() => {
    if (!hasStory || !selected) return setDetail('none')
    const ctl = new AbortController()
    setDetail((d) => (typeof d === 'object' && d.id === selected ? d : 'loading'))
    getJson<StoryDetail>(`/stories/${encodeURIComponent(selected)}?as_of=${asOf}`, ctl.signal)
      .then(setDetail)
      .catch(() => !ctl.signal.aborted && setDetail('error'))
    return () => ctl.abort()
  }, [selected, hasStory, asOf, retry])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    addEventListener('keydown', onKey)
    return () => removeEventListener('keydown', onKey)
  }, [])

  const criticality = useMemo(() => {
    const p = typeof profiles === 'object' ? profiles.find((x) => x.id === profileId) : undefined
    return Object.fromEntries((p?.assets ?? []).map((a) => [a.family, a.criticality])) as Record<string, Criticality>
  }, [profiles, profileId])

  const synthetic = typeof rank === 'object' && [...rank.mine, ...rank.watch].some((r) => isSynthetic(r.id))
  const select = useCallback((id: string, openSheet: boolean) => {
    setSelected(id)
    if (openSheet) setOpen(true)
  }, [])
  const leaveCompare = (id: string) => {
    setCompare(false)
    select(id, true)
  }
  const top = rows.slice(0, 20)
  const presets = typeof profiles === 'object' ? profiles.filter((p) => !p.id.startsWith(WHATIF)) : []
  const families = [...new Set(presets.flatMap((p) => p.assets.map((a) => a.family)))].sort()
  const current = typeof profiles === 'object' ? profiles.find((x) => x.id === profileId) : undefined
  const resetWhatif = () => {
    if (whatif) setProfileId(whatif.base)
    setWhatif(null)
  }

  return (
    <>
      <div className="radar" aria-hidden="true">
        <div className="radar__sweep" />
        {selected && <span key={selected} className="radar__blip" style={blipPos(selected)} />}
      </div>

      <nav className="nav" aria-label={t('nav.aria')}>
        <a className="brand" href="#" aria-label={t('app.title')}>
          <Logo size={30} />
          <span>{t('app.title')}</span>
        </a>
        <label className="nav__field">
          <span className="sr-only">{t('profiles.heading')}</span>
          <select
            value={profileId ?? ''}
            disabled={typeof profiles !== 'object'}
            onChange={(e) => {
              setProfileId(e.target.value)
              setWhatif(null)
              setSelected(null)
              setTab('mine')
            }}
          >
            {profileId?.startsWith(WHATIF) && <option value={profileId}>{t('whatif.option')}</option>}
            {typeof profiles === 'object' &&
              presets.map((p) => (
                <option key={p.id} value={p.id}>
                  {t(`profile.${p.id}`, p.name)}
                </option>
              ))}
            <option value={GLOBAL}>{t('profile.global')}</option>
          </select>
        </label>
        <span className="nav__chip" title={t('asof.help')}>
          <span className="live-dot" aria-hidden="true" />
          {t('asof.label')} <time className="mono" dateTime={asOf}>{day(asOf, lang)}</time>
        </span>
        {synthetic && <span className="nav__chip nav__chip--warn">{t('synthetic.badge')}</span>}
        <button type="button" className="nav__chip nav__toggle" aria-pressed={watchman} onClick={() => setWatchman(!watchman)}>
          {t('mascot.toggle')}
        </button>
        <button type="button" className="nav__lang" onClick={() => setLang(lang === 'en' ? 'fr' : 'en')} lang={lang === 'en' ? 'fr' : 'en'}>
          {t('lang.toggle')}
        </button>
      </nav>

      {watchman && typeof rank === 'object' && (
        <Mascot asOf={asOf} rows={rows} events={events} trends={trends} onHide={() => setWatchman(false)} />
      )}

      <div className="tmwrap">
        <TimeMachine
          asOf={asOf}
          setAsOf={setAsOf}
          events={events}
          playing={playing}
          setPlaying={setPlaying}
          compare={compare}
          setCompare={setCompare}
          showMisses={showMisses}
          setShowMisses={setShowMisses}
        />
      </div>

      <main className={`room${compare ? ' room--compare' : ''}`}>
        <section className={`listcol bezel${open ? ' is-behind' : ''}`} aria-labelledby="list-title">
          <header className="listcol__head">
            <p className="kicker">{t('app.tagline_short')}</p>
            <h1 id="list-title">{profileId === GLOBAL ? t('list.title_global') : t('list.title')}</h1>
            {profileId !== GLOBAL && (
              <div className="tabs" role="tablist">
                {(['mine', 'watch'] as const).map((k) => (
                  <button
                    key={k}
                    role="tab"
                    type="button"
                    aria-selected={tab === k}
                    onClick={() => {
                      setTab(k)
                      setSelected(null)
                    }}
                  >
                    {t(`tab.${k}`)}
                    <span className="mono count">{typeof rank === 'object' ? pick(k === 'mine' ? rank.mine : rank.watch).length : '–'}</span>
                  </button>
                ))}
              </div>
            )}
            <div className="listcol__tools">
              {!compare && (
                <span className="seg" role="group" aria-label={t('view.aria')}>
                  {(['list', 'map'] as const).map((v) => (
                    <button key={v} type="button" className={`pill${view === v ? ' is-on' : ''}`} aria-pressed={view === v} onClick={() => setView(v)}>
                      {t(`view.${v}`)}
                    </button>
                  ))}
                </span>
              )}
              {profileId !== GLOBAL && (
                <button type="button" className={`pill${editing ? ' is-on' : ''}`} aria-pressed={editing} aria-expanded={editing} onClick={() => setEditing(!editing)}>
                  {whatif ? t('whatif.toggle_edited') : t('whatif.toggle')}
                </button>
              )}
              <button type="button" className={`pill${aiOnly ? ' is-on' : ''}`} aria-pressed={aiOnly} onClick={() => setAiOnly(!aiOnly)}>
                {t('ai.toggle')}
              </button>
              {aiOnly && typeof rank === 'object' && (
                <span className="muted small">{fill(t('ai.count'), { n: allRows.filter(isAi).length, total: allRows.length })}</span>
              )}
            </div>
            {editing && profileId !== GLOBAL && current && (
              <WhatIf
                families={families}
                assets={whatif?.assets ?? current.assets}
                edited={whatif !== null}
                failed={whatifFailed}
                onChange={(assets) => setWhatif({ base: whatif?.base ?? current.id, assets })}
                onReset={resetWhatif}
              />
            )}
            <TrendStrip alarms={trends} aiOnly={aiOnly} />
          </header>
          {profiles === 'error' || rank === 'error' ? (
            <div className="state" role="alert">
              <p>{t('list.error')}</p>
              <button type="button" className="btn" onClick={() => setRetry((n) => n + 1)}>
                {t('action.retry')}
              </button>
            </div>
          ) : rank === 'loading' ? (
            <ul className="rank" aria-busy="true" aria-label={t('list.loading')}>
              {Array.from({ length: 7 }, (_, i) => (
                <li key={i} className="row row--skeleton"><span className="skeleton" /></li>
              ))}
            </ul>
          ) : view === 'map' && !compare ? (
            graph === 'error' ? (
              <p className="state" role="alert">{t('map.error')}</p>
            ) : graph === 'loading' ? (
              <div className="map map--loading"><span className="skeleton skeleton--block" /></div>
            ) : (
              <Suspense fallback={<div className="map map--loading"><span className="skeleton skeleton--block" /></div>}>
                <ThreatMap key={profileId} graph={graph} rows={allRows} selected={selected} onSelect={(id) => select(id, true)} />
              </Suspense>
            )
          ) : rows.length === 0 ? (
            <p className="state muted">{aiOnly ? t('ai.empty') : tab === 'mine' ? t('list.empty') : t('list.empty_watch')}</p>
          ) : (
            <>
              {tab === 'watch' && <p className="muted small listcol__note">{t('list.watch_note')}</p>}
              <RankList
                rows={compare ? top : rows}
                selected={selected}
                onSelect={compare ? leaveCompare : select}
                muted={tab === 'watch'}
                later={compare ? laterIn(top) : undefined}
              />
              {compare && typeof events === 'object' && <p className="muted small listcol__foot">{fill(t('compare.hits'), { n: laterIn(top).size })}</p>}
            </>
          )}
        </section>

        {compare ? (
          <section className="listcol bezel" aria-labelledby="cvss-title">
            <header className="listcol__head">
              <p className="kicker">{t('compare.kicker')}</p>
              <h2 id="cvss-title">{t('compare.cvss')}</h2>
              <p className="muted small">{t('compare.note')}</p>
            </header>
            {baseline === 'error' ? (
              <p className="state" role="alert">{t('list.error')}</p>
            ) : baseline === 'loading' ? (
              <p className="state muted">{t('list.loading')}</p>
            ) : (
              <>
                <RankList
                  rows={baseline.map((r) => ({ ...r, title: fill(t('reason.cvss'), { value: String(r.reasons[0]?.value ?? t('unknown')) }) }))}
                  selected={null}
                  idPrefix="cvss"
                  label={t('compare.cvss')}
                  onSelect={(id) => leaveCompare(profileId === GLOBAL ? id : storyOf(id))}
                  later={laterIn(baseline)}
                />
                {typeof events === 'object' && <p className="muted small listcol__foot">{fill(t('compare.hits'), { n: laterIn(baseline).size })}</p>}
              </>
            )}
          </section>
        ) : (
        <aside className={`panel bezel${open ? ' is-open' : ''}`} aria-label={t('panel.aria')}>
          {story ? (
            <StoryPanel
              story={story}
              detail={hasStory ? detail : 'none'}
              criticality={criticality}
              onClose={() => setOpen(false)}
              onRetry={() => setRetry((n) => n + 1)}
            />
          ) : (
            <p className="state muted">{rank === 'loading' ? t('list.loading') : t('panel.empty')}</p>
          )}
        </aside>
        )}
      </main>
    </>
  )
}

// a stable spot on the radar per story, so the same threat always pings in the same place
function blipPos(id: string) {
  let h = 0
  for (const c of id) h = (h * 31 + c.charCodeAt(0)) >>> 0
  const a = (h % 360) * (Math.PI / 180)
  const r = 18 + (h % 23)
  return { left: `${50 + r * Math.cos(a)}%`, top: `${50 + r * Math.sin(a)}%` }
}
