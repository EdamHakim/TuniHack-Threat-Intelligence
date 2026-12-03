import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  cveAsStory,
  getJson,
  isAi,
  postJson,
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
import Assistant from './Assistant'
import Logo from './Logo'
import Mascot from './Mascot'
import { clearMine, loadMine, MINE, saveMine } from './myProfile'
import RankList from './RankList'
import Setup from './Setup'
import StoryPanel from './StoryPanel'
import TimeMachine, { TEST_FROM, TEST_TO } from './TimeMachine'
import TrendStrip from './TrendStrip'
import WhatIf from './WhatIf'

const ThreatMap = lazy(() => import('./ThreatMap')) // the graph library only loads with the map

const LABEL_DAYS = 90 // frozen label window, used only for the hindsight marks
const GLOBAL = ''
// n8n: 24 days in our top 20 from 19 Dec 2025, 82 days before CISA KEV; the CVSS baseline never had it
// (eval/replay-test.json, eval/evidence-test.json). Picked over one-day hits so it stays on screen.
const SCENARIO_CVE = 'CVE-2025-68613'
const NONE: StorySummary[] = []
const STATE = 'grid justify-items-start gap-3.5 px-6 py-9' // empty, error and loading messages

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
  const [stopAt, setStopAt] = useState<string | null>(null)
  const [rankDay, setRankDay] = useState<string | null>(null) // the day the shown lists belong to
  const [baselineDay, setBaselineDay] = useState<string | null>(null)
  const [scenario, setScenario] = useState<'idle' | 'loading' | 'error'>('idle')
  const [baseline, setBaseline] = useState<Load<StorySummary[]>>('loading')
  const [aiOnly, setAiOnly] = useState(false)
  const [trends, setTrends] = useState<Load<TrendAlarm[]>>('loading')
  const [view, setView] = useState<'list' | 'map'>('list')
  const [graph, setGraph] = useState<Load<GraphResponse>>('loading')
  const [editing, setEditing] = useState(false)
  const [families, setFamilies] = useState<string[]>([])
  const [whatif, setWhatif] = useState<{ base: string; assets: Asset[] } | null>(null)
  const [whatifFailed, setWhatifFailed] = useState(false)
  const [mine, setMine] = useState<Asset[] | null>(loadMine)
  const [mineId, setMineId] = useState<string | null>(null)
  // a link naming a preset or Global wins; no link, or last visit's stale mine- id, opens my profile
  const mineOpens = useRef(((h) => h === null || h.startsWith(MINE))(readHash().profile))
  const [setup, setSetup] = useState(() => mine === null && mineOpens.current)
  const [askAvailable, setAskAvailable] = useState(false)
  const [askOpen, setAskOpenState] = useState(() => {
    try {
      return localStorage.getItem('rassad.ask') !== 'off'
    } catch {
      return true
    }
  })
  const setAskOpen = (on: boolean) => {
    setAskOpenState(on)
    try {
      localStorage.setItem('rassad.ask', on ? 'on' : 'off')
    } catch {
      // storage blocked: the choice lasts for this visit only
    }
  }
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
      .then((r) => {
        setRank('cves' in r ? { mine: r.cves.map(cveAsStory), watch: [] } : { mine: r.stories, watch: r.global_watch })
        setRankDay(asOf)
      })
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
      .then((r) => {
        setBaseline(r.cves.map(cveAsStory))
        setBaselineDay(asOf)
      })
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

  // any pause ends the real-case replay; Play then runs at the normal pace to the end of the window
  useEffect(() => {
    if (!playing) setStopAt(null)
  }, [playing])

  // the dates come from the global replay events, so the demo shows what the replay computed
  const playScenario = () => {
    setScenario('loading')
    getJson<ReplayResponse>(`/replay/events?${new URLSearchParams({ from: TEST_FROM, to: TEST_TO })}`)
      .then((r) => {
        const e = r.events.find((x) => x.cve_id === SCENARIO_CVE)
        if (!e?.first_top20) return setScenario('error')
        setScenario('idle')
        setProfileId(GLOBAL)
        setWhatif(null)
        setSetup(false)
        setTab('mine')
        setAiOnly(false)
        // a stale list would reset the selection before the global one loads; retry refetches even if nothing else changed
        setRank('loading')
        setRankDay(null)
        setRetry((n) => n + 1)
        setSelected(SCENARIO_CVE)
        setCompare(true)
        setAsOf(e.first_top20 < TEST_FROM ? TEST_FROM : e.first_top20)
        setStopAt(e.kev_date)
        setPlaying(true)
      })
      .catch(() => setScenario('error'))
  }

  useEffect(() => {
    // the family vocabulary POST /profiles accepts; until it loads the editor shows the current profile's families
    getJson<string[]>('/families').then(setFamilies).catch(() => {})
  }, [])

  // the server keeps profiles in memory only, so my saved families are posted again on every load and save
  useEffect(() => {
    if (mine === null || !families.length) return
    const known = new Set(families) // a family dropped from the vocabulary would make the post fail with 422
    const p: Profile = { id: `${MINE}${crypto.randomUUID().slice(0, 8)}`, name: 'My profile', assets: mine.filter((a) => known.has(a.family)) }
    postJson<Profile>('/profiles', p)
      .then((made) => {
        const open = mineOpens.current // read now: the updater below runs later, after the reset
        mineOpens.current = false
        setMineId(made.id)
        setProfiles((ps) => (typeof ps === 'object' ? [...ps, made] : ps))
        setProfileId((cur) => (open || cur === null || cur.startsWith(MINE) ? made.id : cur))
      })
      .catch(() => {})
  }, [mine, families])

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
  const laterIn = (list: StorySummary[]) => new Set(list.filter((r) => laterCves.has(r.id)).map((r) => r.id))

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

  const select = useCallback((id: string, openSheet: boolean) => {
    setSelected(id)
    if (openSheet) setOpen(true)
  }, [])
  // a cited story may sit in the other tab, or be hidden by the AI filter
  const rankedIds = new Set(typeof rank === 'object' ? [...rank.mine, ...rank.watch].map((r) => r.id) : [])
  const showCited = (id: string) => {
    if (typeof rank === 'object') setTab(rank.watch.some((r) => r.id === id) ? 'watch' : 'mine')
    setAiOnly(false)
    setCompare(false)
    select(id, true)
  }
  const leaveCompare = (id: string) => {
    setCompare(false)
    select(id, true)
  }
  const top = rows.slice(0, 20)
  const presets = typeof profiles === 'object' ? profiles.filter((p) => !p.id.startsWith(WHATIF) && !p.id.startsWith(MINE)) : []
  const saveSetup = (assets: Asset[]) => {
    saveMine(assets)
    mineOpens.current = true
    setMine(assets)
    setWhatif(null)
    setSelected(null)
    setSetup(false)
  }
  const resetSetup = () => {
    clearMine()
    setMine(null)
    setMineId(null)
    setProfileId(presets[0]?.id ?? GLOBAL)
  }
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

      <nav className="sticky top-[calc(env(safe-area-inset-top,0px)+14px)] z-10 mx-auto mt-3.5 flex w-fit max-w-[calc(100%-32px)] flex-wrap items-center gap-2 rounded-full border border-line bg-[rgb(10_22_36/0.82)] py-1.75 pr-2 pl-2.5 shadow-[0_12px_40px_-12px_rgb(0_0_0/0.7),inset_0_1px_0_rgb(240_244_248/0.05)] backdrop-blur-[14px] max-[1023px]:relative max-[1023px]:top-0 max-[520px]:justify-center max-[520px]:rounded-3xl" aria-label={t('nav.aria')}>
        <a className="flex items-center gap-2.25 pr-2 text-[13px] [font-weight:650] tracking-[0.14em] text-ice no-underline" href="#" aria-label={t('app.title')}>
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
            {mineId && <option value={mineId}>{t('profile.mine')}</option>}
            {typeof profiles === 'object' &&
              presets.map((p) => (
                <option key={p.id} value={p.id}>
                  {t(`profile.${p.id}`, p.name)}
                </option>
              ))}
            <option value={GLOBAL}>{t('profile.global')}</option>
          </select>
        </label>
        <button type="button" className="nav-pill cursor-pointer border-line bg-ice/3 text-ice-2 aria-pressed:text-teal" aria-pressed={setup} onClick={() => setSetup(!setup || mine === null)}>
          {t('mine.edit')}
        </button>
        <span className="nav-pill inline-flex items-center gap-2 border-line bg-ice/3 text-ice-2 [&_time]:text-ice" title={t('asof.help')}>
          <span className="size-1.75 rounded-[50%] bg-teal shadow-[0_0_0_3px_var(--color-teal-soft)]" aria-hidden="true" />
          {t('asof.label')} <time className="mono" dateTime={asOf}>{day(asOf, lang)}</time>
        </span>
        <button type="button" className="nav-pill inline-flex items-center gap-2 border-line bg-ice/3 text-ice-2 cursor-pointer aria-[pressed=false]:text-ice-3" aria-pressed={watchman} onClick={() => setWatchman(!watchman)}>
          {t('mascot.toggle')}
        </button>
        {askAvailable && (
          <button type="button" className="nav-pill inline-flex items-center gap-2 border-line bg-ice/3 text-ice-2 cursor-pointer aria-[pressed=false]:text-ice-3" aria-pressed={askOpen} onClick={() => setAskOpen(!askOpen)}>
            {t('ask.toggle')}
          </button>
        )}
        <button type="button" className="nav-pill cursor-pointer border-transparent bg-teal font-semibold text-[#052421] hover:bg-[#5ee0d1]" onClick={() => setLang(lang === 'en' ? 'fr' : 'en')} lang={lang === 'en' ? 'fr' : 'en'}>
          {t('lang.toggle')}
        </button>
      </nav>

      {watchman && !setup && typeof rank === 'object' && (
        <Mascot asOf={asOf} rows={rows} events={events} trends={trends} onHide={() => setWatchman(false)} />
      )}

      <div className="mx-auto mt-4.5 max-w-[1480px] px-[clamp(16px,3vw,40px)]">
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
          stopAt={stopAt}
          ready={rankDay === asOf && (!compare || baselineDay === asOf)}
          scenario={scenario}
          scenarioCve={SCENARIO_CVE}
          onScenario={playScenario}
        />
      </div>

      {setup ? (
        <Setup
          key={mine ? 'edit' : 'new'}
          presets={presets}
          families={families.length ? families : [...new Set(presets.flatMap((p) => p.assets.map((a) => a.family)))]}
          initial={mine && families.length ? mine.filter((a) => families.includes(a.family)) : mine}
          onSave={saveSetup}
          onCancel={mine ? () => setSetup(false) : undefined}
          onReset={mine ? resetSetup : undefined}
        />
      ) : (
      <main className={`mx-auto grid max-w-[1480px] [align-items:start] gap-4.5 px-[clamp(16px,3vw,40px)] pt-5.5 pb-10 max-[1023px]:grid-cols-[1fr] ${compare ? 'grid-cols-2' : 'grid-cols-[minmax(0,42fr)_minmax(0,58fr)]'}`}>
        <section className={`bezel sticky top-21 flex max-h-[calc(100dvh-100px)] flex-col overflow-hidden [&>*]:rounded-none [&>:first-child]:rounded-t-panel [&>:last-child]:rounded-b-panel max-[1023px]:static max-[1023px]:max-h-none${open ? ' is-behind' : ''}`} aria-labelledby="list-title">
          <header className="grid gap-1.5 border-b border-line px-5.5 pt-5.5 pb-3.5">
            <p className="kicker">{t('app.tagline_short')}</p>
            <h1 id="list-title" className="text-[clamp(20px,2vw,25px)]">{profileId === GLOBAL ? t('list.title_global') : t('list.title')}</h1>
            {profileId !== GLOBAL && (
              <div className="mt-2.5 flex w-fit gap-1.5 rounded-full bg-[rgb(7_17_29/0.6)] p-1" role="tablist">
                {(['mine', 'watch'] as const).map((k) => (
                  <button
                    key={k}
                    role="tab"
                    type="button"
                    aria-selected={tab === k}
                    className="inline-flex cursor-pointer items-center gap-2 rounded-full border-0 bg-transparent px-3.5 py-1.75 text-[13px] text-ice-2 transition-[background,color] duration-200 ease-[ease] aria-selected:bg-navy-2 aria-selected:text-ice"
                    onClick={() => {
                      setTab(k)
                      setSelected(null)
                    }}
                  >
                    {t(`tab.${k}`)}
                    <span className="mono text-[12px] text-teal">{typeof rank === 'object' ? pick(k === 'mine' ? rank.mine : rank.watch).length : '–'}</span>
                  </button>
                ))}
              </div>
            )}
            <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-2">
              {!compare && (
                <span className="inline-flex gap-1" role="group" aria-label={t('view.aria')}>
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
                families={families.length ? families : current.assets.map((a) => a.family)}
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
            <div className={STATE} role="alert">
              <p>{t('list.error')}</p>
              <button type="button" className="btn" onClick={() => setRetry((n) => n + 1)}>
                {t('action.retry')}
              </button>
            </div>
          ) : rank === 'loading' ? (
            <ul className="rank" aria-busy="true" aria-label={t('list.loading')}>
              {Array.from({ length: 7 }, (_, i) => (
                <li key={i} className="block cursor-default grid-cols-[2.4em_minmax(0,1fr)_auto] items-center gap-3 rounded-2xl border border-transparent px-3.5 py-3 [transition:background_0.25s_var(--ease-out-expo),border-color_0.25s,opacity_0.25s] hover:bg-ice/3"><span className="skeleton" /></li>
              ))}
            </ul>
          ) : view === 'map' && !compare ? (
            graph === 'error' ? (
              <p className={STATE} role="alert">{t('map.error')}</p>
            ) : graph === 'loading' ? (
              <div className="map p-4"><span className="skeleton skeleton--block h-full" /></div>
            ) : (
              <Suspense fallback={<div className="map p-4"><span className="skeleton skeleton--block h-full" /></div>}>
                <ThreatMap key={profileId} graph={graph} rows={allRows} selected={selected} onSelect={(id) => select(id, true)} />
              </Suspense>
            )
          ) : rows.length === 0 ? (
            <p className={`${STATE} muted`}>{aiOnly ? t('ai.empty') : tab === 'mine' ? t('list.empty') : t('list.empty_watch')}</p>
          ) : (
            <>
              {tab === 'watch' && <p className="muted small px-5.5 pt-3">{t('list.watch_note')}</p>}
              <RankList
                rows={compare ? top : rows}
                selected={selected}
                onSelect={compare ? leaveCompare : select}
                muted={tab === 'watch'}
                later={compare ? laterIn(top) : undefined}
              />
              {compare && typeof events === 'object' && <p className="muted small border-t border-line px-5.5 pt-2.5 pb-3.5">{fill(t('compare.hits'), { n: laterIn(top).size })}</p>}
            </>
          )}
        </section>

        {compare ? (
          <section className="bezel sticky top-21 flex max-h-[calc(100dvh-100px)] flex-col [&>*]:rounded-none [&>:first-child]:rounded-t-panel [&>:last-child]:rounded-b-panel max-[1023px]:static max-[1023px]:max-h-none" aria-labelledby="cvss-title">
            <header className="grid gap-1.5 border-b border-line px-5.5 pt-5.5 pb-3.5">
              <p className="kicker">{t('compare.kicker')}</p>
              <h2 id="cvss-title" className="text-[clamp(20px,2vw,25px)]">{t('compare.cvss')}</h2>
              <p className="muted small">{t('compare.note')}</p>
            </header>
            {baseline === 'error' ? (
              <p className={STATE} role="alert">{t('list.error')}</p>
            ) : baseline === 'loading' ? (
              <p className={`${STATE} muted`}>{t('list.loading')}</p>
            ) : (
              <>
                <RankList
                  rows={baseline.map((r) => ({ ...r, title: fill(t('reason.cvss'), { value: String(r.reasons[0]?.value ?? t('unknown')) }) }))}
                  selected={null}
                  idPrefix="cvss"
                  label={t('compare.cvss')}
                  onSelect={(id) => leaveCompare(id)}
                  later={laterIn(baseline)}
                />
                {typeof events === 'object' && <p className="muted small border-t border-line px-5.5 pt-2.5 pb-3.5">{fill(t('compare.hits'), { n: laterIn(baseline).size })}</p>}
              </>
            )}
          </section>
        ) : (
        <aside
          className={`bezel min-h-[60vh] max-[1023px]:fixed max-[1023px]:inset-0 max-[1023px]:z-20 max-[1023px]:overflow-y-auto max-[1023px]:rounded-none max-[1023px]:bg-ground max-[1023px]:px-0 max-[1023px]:pt-[env(safe-area-inset-top,0px)] max-[1023px]:pb-[env(safe-area-inset-bottom,0px)] max-[1023px]:[&>*]:min-h-full max-[1023px]:[&>*]:rounded-none ${open ? 'max-[1023px]:[translate:0_0] max-[1023px]:[transition:translate_0.45s_var(--ease-out-expo)]' : 'max-[1023px]:invisible max-[1023px]:[translate:0_100%] max-[1023px]:[transition:translate_0.45s_var(--ease-out-expo),visibility_0s_0.45s]'}`}
          aria-label={t('panel.aria')}>
          {story ? (
            <StoryPanel
              story={story}
              detail={hasStory ? detail : 'none'}
              criticality={criticality}
              onClose={() => setOpen(false)}
              onRetry={() => setRetry((n) => n + 1)}
              asOf={asOf}
            />
          ) : (
            <p className={`${STATE} muted`}>{rank === 'loading' ? t('list.loading') : t('panel.empty')}</p>
          )}
        </aside>
        )}

      </main>
      )}

      {!setup && profileId !== null && (
        <Assistant
          profileId={profileId}
          asOf={asOf}
          rankedIds={rankedIds}
          open={askOpen}
          onOpen={() => setAskOpen(true)}
          onClose={() => setAskOpen(false)}
          onAvailable={setAskAvailable}
          onSelect={showCited}
        />
      )}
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
