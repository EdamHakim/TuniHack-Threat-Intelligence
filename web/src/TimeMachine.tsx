import { useEffect, useMemo } from 'react'
import type { ReplayEvent } from './api'
import { addDays, day, daysBetween, fill } from './format'
import { useT } from './i18n'

// the frozen test window (AGENTS.md); the replay never leaves it
export const TEST_FROM = '2025-07-01'
export const TEST_TO = '2026-06-30'
const SPAN = daysBetween(TEST_FROM, TEST_TO)
const TICK_MS = 650
export const BANNER_DAYS = 4 // keep a confirmation on screen for a few replay days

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
}

export default function TimeMachine(p: Props) {
  const { t, lang } = useT()
  const { asOf, setAsOf, playing, setPlaying } = p
  const idx = daysBetween(TEST_FROM, asOf)

  useEffect(() => {
    if (!playing) return
    if (asOf >= TEST_TO) return setPlaying(false)
    const id = setTimeout(() => setAsOf(addDays(asOf, 1)), TICK_MS)
    return () => clearTimeout(id)
  }, [playing, asOf, setAsOf, setPlaying])

  const past = useMemo(() => (typeof p.events === 'object' ? p.events.filter((e) => e.kev_date <= asOf) : []), [p.events, asOf])
  const caught = past.filter((e) => e.lead_days !== null)
  const missed = past.filter((e) => e.lead_days === null)
  const leads = caught.map((e) => e.lead_days!).sort((a, b) => a - b)
  const median = leads.length ? leads[Math.floor(leads.length / 2)] : null
  const latest = [...past].reverse().find((e) => daysBetween(e.kev_date, asOf) < BANNER_DAYS)

  return (
    <section className="tm bezel" aria-label={t('tm.aria')}>
      <div className="tm__inner">
        <div className="tm__controls">
          <p className="kicker">{t('tm.kicker')}</p>
          <div className="tm__buttons">
            <button type="button" className="tm__btn" onClick={() => setAsOf(addDays(asOf, -1))} disabled={asOf <= TEST_FROM} aria-label={t('tm.back')}>‹</button>
            <button
              type="button"
              className="tm__btn tm__btn--play"
              onClick={() => {
                if (!playing && asOf >= TEST_TO) setAsOf(TEST_FROM)
                setPlaying(!playing)
              }}
              aria-pressed={playing}
            >
              {playing ? t('tm.pause') : t('tm.play')}
            </button>
            <button type="button" className="tm__btn" onClick={() => setAsOf(addDays(asOf, 1))} disabled={asOf >= TEST_TO} aria-label={t('tm.fwd')}>›</button>
          </div>
        </div>

        <div className="tm__track">
          <div className="tm__ticks" aria-hidden="true">
            {past.map((e) => (
              <span
                key={e.cve_id}
                className={`tm__tick${e.lead_days === null ? ' tm__tick--miss' : ''}`}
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
          <div className="tm__ends mono small muted">
            <span>{day(TEST_FROM, lang)}</span>
            <time dateTime={asOf} className="tm__now">{day(asOf, lang)}</time>
            <span>{day(TEST_TO, lang)}</span>
          </div>
        </div>

        <div className="tm__score" aria-live="polite">
          {p.events === 'loading' ? (
            <span className="muted small">{t('tm.loading')}</span>
          ) : p.events === 'error' ? (
            <span className="small" role="alert">{t('tm.error')}</span>
          ) : past.length === 0 ? (
            <span className="muted small">{t('tm.counter_none')}</span>
          ) : (
            <>
              <span className="tm__big mono">
                {caught.length}<span className="muted">/{past.length}</span>
              </span>
              <span className="small">{t('tm.counter')}</span>
              {median !== null && <span className="small tm__median">{fill(t('tm.median'), { days: median })}</span>}
            </>
          )}
        </div>

        <div className="tm__toggles">
          <label className="toggle">
            <input type="checkbox" checked={p.compare} onChange={(e) => p.setCompare(e.target.checked)} />
            <span>{t('tm.compare')}</span>
          </label>
          <label className="toggle">
            <input type="checkbox" checked={p.showMisses} onChange={(e) => p.setShowMisses(e.target.checked)} />
            <span>{fill(t('tm.misses'), { n: missed.length })}</span>
          </label>
        </div>
      </div>

      {latest && (
        <p key={latest.cve_id} className={`tm__banner${latest.lead_days === null ? ' tm__banner--miss' : ''}`} role="status">
          <span className="tm__pulse" aria-hidden="true" />
          {fill(t(latest.lead_days === null ? 'tm.missed' : 'tm.flagged'), {
            cve: latest.cve_id,
            date: day(latest.kev_date, lang),
            days: latest.lead_days ?? 0,
          })}
          <span className="mono small muted"> · CISA KEV · {day(latest.kev_date, lang)}</span>
        </p>
      )}

      {p.showMisses && (
        <div className="tm__misses">
          <p className="kicker">{t('tm.misses_title')}</p>
          {typeof p.events !== 'object' ? (
            <p className="muted small">{t(p.events === 'error' ? 'tm.error' : 'tm.loading')}</p>
          ) : missed.length === 0 ? (
            <p className="muted small">{t('tm.misses_empty')}</p>
          ) : (
            <ul>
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
