import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  cveAsStory,
  getJson,
  isSynthetic,
  type Criticality,
  type GlobalRankResponse,
  type Profile,
  type RankResponse,
  type StoryDetail,
  type StorySummary,
} from './api'
import { day } from './format'
import { useT } from './i18n'
import Logo from './Logo'
import RankList from './RankList'
import StoryPanel from './StoryPanel'

// shortcut: fixed day until the Time Machine (F8) drives as_of
const AS_OF = '2025-08-01'
const GLOBAL = ''
const NONE: StorySummary[] = []

type Rank = { mine: StorySummary[]; watch: StorySummary[] }
type Load<T> = T | 'loading' | 'error'

function readHash() {
  const p = new URLSearchParams(location.hash.slice(1))
  return { profile: p.get('profile'), story: p.get('story') }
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
    setRank('loading')
    const q = new URLSearchParams({ as_of: AS_OF, ...(profileId ? { profile: profileId } : {}) })
    getJson<RankResponse | GlobalRankResponse>(`/rank?${q}`, ctl.signal)
      .then((r) =>
        setRank('cves' in r ? { mine: r.cves.map(cveAsStory), watch: [] } : { mine: r.stories, watch: r.global_watch }),
      )
      .catch(() => {
        if (!ctl.signal.aborted) setRank('error')
      })
    return () => ctl.abort()
  }, [profileId, retry])

  const rows = typeof rank === 'object' ? (tab === 'mine' ? rank.mine : rank.watch) : NONE
  const story = rows.find((r) => r.id === selected) ?? null

  // keep a valid selection: the hash one if it is in this list, otherwise the top story
  useEffect(() => {
    if (typeof rank === 'object' && !rows.some((r) => r.id === selected)) setSelected(rows[0]?.id ?? null)
  }, [rank, rows, selected])

  useEffect(() => {
    if (profileId === null) return
    const p = new URLSearchParams({ profile: profileId, ...(selected ? { story: selected } : {}) })
    history.replaceState(null, '', `#${p}`)
  }, [profileId, selected])

  // the global ranking is CVE-level: those rows have no story yet
  const hasStory = story !== null && profileId !== GLOBAL
  useEffect(() => {
    if (!hasStory || !selected) return setDetail('none')
    const ctl = new AbortController()
    setDetail('loading')
    getJson<StoryDetail>(`/stories/${encodeURIComponent(selected)}?as_of=${AS_OF}`, ctl.signal)
      .then(setDetail)
      .catch(() => !ctl.signal.aborted && setDetail('error'))
    return () => ctl.abort()
  }, [selected, hasStory, retry])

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

  return (
    <>
      <div className="radar" aria-hidden="true">
        <div className="radar__sweep" />
        {selected && <span key={selected} className="radar__blip" style={blipPos(selected)} />}
      </div>

      <nav className="nav" aria-label={t('nav.aria')}>
        <a className="brand" href="#" aria-label="RASSAD">
          <Logo size={30} />
          <span>RASSAD</span>
        </a>
        <label className="nav__field">
          <span className="sr-only">{t('profiles.heading')}</span>
          <select
            value={profileId ?? ''}
            disabled={typeof profiles !== 'object'}
            onChange={(e) => {
              setProfileId(e.target.value)
              setSelected(null)
              setTab('mine')
            }}
          >
            {typeof profiles === 'object' &&
              profiles.map((p) => (
                <option key={p.id} value={p.id}>
                  {t(`profile.${p.id}`, p.name)}
                </option>
              ))}
            <option value={GLOBAL}>{t('profile.global')}</option>
          </select>
        </label>
        <span className="nav__chip" title={t('asof.help')}>
          <span className="live-dot" aria-hidden="true" />
          {t('asof.label')} <time className="mono" dateTime={AS_OF}>{day(AS_OF, lang)}</time>
        </span>
        {synthetic && <span className="nav__chip nav__chip--warn">{t('synthetic.badge')}</span>}
        <button type="button" className="nav__lang" onClick={() => setLang(lang === 'en' ? 'fr' : 'en')} lang={lang === 'en' ? 'fr' : 'en'}>
          {t('lang.toggle')}
        </button>
      </nav>

      <main className="room">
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
                    <span className="mono count">{typeof rank === 'object' ? (k === 'mine' ? rank.mine : rank.watch).length : '–'}</span>
                  </button>
                ))}
              </div>
            )}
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
          ) : rows.length === 0 ? (
            <p className="state muted">{tab === 'mine' ? t('list.empty') : t('list.empty_watch')}</p>
          ) : (
            <>
              {tab === 'watch' && <p className="muted small listcol__note">{t('list.watch_note')}</p>}
              <RankList rows={rows} selected={selected} onSelect={select} muted={tab === 'watch'} />
            </>
          )}
        </section>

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
