import { useEffect, useMemo } from 'react'
import type { ReplayEvent } from './api'
import { addDays, day, daysBetween, fill } from './format'
import { useT } from './i18n'

// the frozen test window (AGENTS.md); the replay never leaves it
export const TEST_FROM = '2025-07-01'
export const TEST_TO = '2026-06-30'
const SPAN = daysBetween(TEST_FROM, TEST_TO)
const TICK_MS = 650
const FAST_MS = 220 // the real-case replay crosses ~90 days, so it runs faster to fit the demo
export const BANNER_DAYS = 4 // keep a confirmation on screen for a few replay days

const BTN =
  'h-8.5 cursor-pointer rounded-full border px-2.5 py-0 transition-[background,border-color] duration-200 ease-[ease] hover:not-disabled:border-[rgb(52_209_191/0.5)] disabled:cursor-default disabled:opacity-35'
const STEP = `${BTN} min-w-8.5 border-line bg-ice/3 text-[16px]`
const PLAY = `${BTN} min-w-23 text-[13px] font-semibold`
// a confirmed CVE the model flagged (hit) or missed, in the banner and its pulse
const BANNER = {
  hit: 'border-t-[rgb(255_107_107/0.3)] bg-[linear-gradient(90deg,rgb(255_107_107/0.12),rgb(16_38_63/0.7))]',
  miss: 'border-t-[rgb(245_184_74/0.35)] bg-[linear-gradient(90deg,rgb(245_184_74/0.1),rgb(16_38_63/0.7))]',
}

type Props = {
  asOf: string
  setAsOf: (d: string) => void
  events: ReplayEvent[] | 'loading' | 'error'
  playing: boolean
  setPlaying: (p: boolean) => void
  compare: boolean
  setCompare: (c: boolean) => void
  showMisses: boolean
  setShowMisses: (m: boolean) => void
  stopAt: string | null // a real-case replay pauses on its KEV date
  ready: boolean // the day's lists have loaded; playback waits so every day is actually seen
  scenario: 'idle' | 'loading' | 'error'
  scenarioCve: string
  onScenario: () => void
}

export default function TimeMachine(p: Props) {
  const { t, lang } = useT()
  const { asOf, setAsOf, playing, setPlaying } = p
  const idx = daysBetween(TEST_FROM, asOf)

  useEffect(() => {
    if (!playing) return
    if (asOf >= (p.stopAt ?? TEST_TO)) return setPlaying(false)
    if (!p.ready) return
    const id = setTimeout(() => setAsOf(addDays(asOf, 1)), p.stopAt ? FAST_MS : TICK_MS)
    return () => clearTimeout(id)
  }, [playing, asOf, setAsOf, setPlaying, p.stopAt, p.ready])

  const past = useMemo(() => (typeof p.events === 'object' ? p.events.filter((e) => e.kev_date <= asOf) : []), [p.events, asOf])
  const caught = past.filter((e) => e.lead_days !== null)
  const missed = past.filter((e) => e.lead_days === null)
  const leads = caught.map((e) => e.lead_days!).sort((a, b) => a - b)
  const median = leads.length ? leads[Math.floor(leads.length / 2)] : null
  const recent = [...past].reverse().filter((e) => daysBetween(e.kev_date, asOf) < BANNER_DAYS)
  // several CVEs can share a KEV date; the real case's punchline must be its own banner
  const latest = recent.find((e) => e.cve_id === p.scenarioCve && e.kev_date === recent[0].kev_date) ?? recent[0]

  return (
    <section
      className="tm bezel [&>*]:rounded-none [&>:first-child]:rounded-t-panel [&>:last-child]:rounded-b-panel [&>:only-child]:rounded-panel"
      aria-label={t('tm.aria')}>
      <div className="grid grid-cols-[auto_minmax(300px,1fr)_auto_auto] items-center gap-x-6.5 gap-y-3.5 px-5 py-3.5 max-[1180px]:grid-cols-[auto_minmax(0,1fr)] max-[640px]:grid-cols-[1fr]">
        <div className="grid gap-2">
          <p className="kicker max-w-[20ch]">{t('tm.kicker')}</p>
          <div className="flex gap-1.5">
            <button type="button" className={STEP} onClick={() => setAsOf(addDays(asOf, -1))} disabled={asOf <= TEST_FROM} aria-label={t('tm.back')}>‹</button>
            <button
              type="button"
              className={`${PLAY} ${playing ? 'border-[rgb(52_209_191/0.5)] bg-teal-soft text-teal' : 'border-transparent bg-teal text-[#052421] hover:bg-[#5ee0d1]'}`}
              onClick={() => {
                if (!playing && asOf >= TEST_TO) setAsOf(TEST_FROM)
                setPlaying(!playing)
              }}
              aria-pressed={playing}
            >
              {playing ? t('tm.pause') : t('tm.play')}
            </button>
            <button type="button" className={STEP} onClick={() => setAsOf(addDays(asOf, 1))} disabled={asOf >= TEST_TO} aria-label={t('tm.fwd')}>›</button>
          </div>
        </div>

        <div className="relative grid gap-1.5 pt-3">
          <div className="absolute inset-x-2.25 top-0 h-2.5" aria-hidden="true">
            {past.map((e) => (
              <span
                key={e.cve_id}
                className={`absolute top-0 h-2.5 w-0.5 rounded-[2px] [translate:-1px_0] [animation:tick-in_0.4s_var(--ease-out-expo)] ${e.lead_days === null ? 'bg-amber' : 'bg-red'}`}
                style={{ left: `${(daysBetween(TEST_FROM, e.kev_date) / SPAN) * 100}%` }}
              />
            ))}
          </div>
          <input
            type="range"
            min={0}
            max={SPAN}
            value={idx}
            aria-label={t('tm.slider')}
            aria-valuetext={day(asOf, lang)}
            onChange={(e) => {
              setPlaying(false)
              setAsOf(addDays(TEST_FROM, Number(e.target.value)))
            }}
          />
          <div className="mono small muted flex justify-between gap-2 [&>*]:whitespace-nowrap">
            <span>{day(TEST_FROM, lang)}</span>
            <time dateTime={asOf} className="font-medium text-teal">{day(asOf, lang)}</time>
            <span>{day(TEST_TO, lang)}</span>
          </div>
        </div>

        <div className="grid max-w-[24ch] gap-0.5" aria-live="polite">
          {p.events === 'loading' ? (
            <span className="muted small">{t('tm.loading')}</span>
          ) : p.events === 'error' ? (
            <span className="small" role="alert">{t('tm.error')}</span>
          ) : past.length === 0 ? (
            <span className="muted small">{t('tm.counter_none')}</span>
          ) : (
            <>
              <span className="mono text-[30px] leading-none text-ice">
                {caught.length}<span className="muted text-[18px]">/{past.length}</span>
              </span>
              <span className="small">{t('tm.counter')}</span>
              {median !== null && <span className="small text-teal">{fill(t('tm.median'), { days: median })}</span>}
            </>
          )}
        </div>

        <div className="grid gap-1.5">
          <label className="toggle">
            <input type="checkbox" checked={p.compare} onChange={(e) => p.setCompare(e.target.checked)} />
            <span>{t('tm.compare')}</span>
          </label>
          <label className="toggle">
            <input type="checkbox" checked={p.showMisses} onChange={(e) => p.setShowMisses(e.target.checked)} />
            <span>{fill(t('tm.misses'), { n: missed.length })}</span>
          </label>
          <button type="button" className={`${PLAY} border-line bg-ice/3 text-ice-2`} onClick={p.onScenario} disabled={p.scenario === 'loading'} title={t('tm.scenario_help')}>
            {fill(t(p.scenario === 'error' ? 'tm.scenario_error' : 'tm.scenario'), { cve: p.scenarioCve })}
          </button>
        </div>
      </div>

      {latest && (
        <p key={latest.cve_id} className={`flex flex-wrap items-center gap-x-2.5 gap-y-1 border-t px-5 py-3 [animation:banner-in_0.5s_var(--ease-out-expo)] ${BANNER[latest.lead_days === null ? 'miss' : 'hit']}`} role="status">
          <span
            className={`size-2 rounded-[50%] [box-shadow:0_0_0_0_rgb(255_107_107/0.6)] [animation:pulse_1.6s_ease-out_infinite] ${latest.lead_days === null ? 'bg-amber' : 'bg-red'}`}
            aria-hidden="true"
          />
          {fill(t(latest.lead_days === null ? 'tm.missed' : 'tm.flagged'), {
            cve: latest.cve_id,
            date: day(latest.kev_date, lang),
            days: latest.lead_days ?? 0,
          })}
          <span className="mono small muted"> · CISA KEV · {day(latest.kev_date, lang)}</span>
        </p>
      )}

      {p.showMisses && (
        <div className="grid gap-2 border-t border-line px-5 pt-3 pb-4">
          <p className="kicker">{t('tm.misses_title')}</p>
          {typeof p.events !== 'object' ? (
            <p className="muted small">{t(p.events === 'error' ? 'tm.error' : 'tm.loading')}</p>
          ) : missed.length === 0 ? (
            <p className="muted small">{t('tm.misses_empty')}</p>
          ) : (
            <ul className="m-0 flex max-h-30 list-none flex-wrap gap-x-4.5 gap-y-1.5 overflow-y-auto p-0">
              {missed.map((e) => (
                <li key={e.cve_id} className="small">
                  <span className="mono">{e.cve_id}</span> <span className="muted">· {fill(t('tm.miss_row'), { date: day(e.kev_date, lang) })}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  )
}
