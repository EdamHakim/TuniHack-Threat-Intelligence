import { useState } from 'react'
import type { ReplayEvent, StorySummary, TrendAlarm } from './api'
import { day, daysBetween, fill } from './format'
import { useT } from './i18n'
import { BANNER_DAYS } from './TimeMachine'

type Pose = 'idle' | 'talk' | 'celebrate' | 'sleep' | 'surprised' | 'sorry'
type R = [x: number, y: number, w: number, h: number, fill: string]

const SKIN = '#f0c9a0'
const INK = '#07111d'
const CLOAK = 'var(--color-navy-2)'
const TEAL = 'var(--color-teal)'

// the watchman, drawn on a 12 x 16 grid from parts; each pose swaps eyes, mouth and arms
const HOOD: R[] = [[3, 0, 6, 1, TEAL], [2, 1, 8, 1, TEAL], [2, 2, 1, 4, TEAL], [9, 2, 1, 4, TEAL]]
const FACE: R[] = [[3, 2, 6, 4, SKIN]]
const BODY: R[] = [[2, 6, 8, 6, CLOAK], [2, 10, 8, 1, TEAL], [5, 7, 2, 2, TEAL]]
const LEG_L: R[] = [[3, 12, 2, 3, CLOAK], [3, 15, 2, 1, INK]]
const LEG_R: R[] = [[7, 12, 2, 3, CLOAK], [7, 15, 2, 1, INK]]

const EYES: Record<Pose, R[]> = {
  idle: [[4, 3, 1, 1, INK], [7, 3, 1, 1, INK]],
  talk: [[4, 3, 1, 1, INK], [7, 3, 1, 1, INK]],
  celebrate: [[4, 3, 1, 0.5, INK], [7, 3, 1, 0.5, INK]],
  sleep: [[3.75, 4, 1.5, 0.4, INK], [6.75, 4, 1.5, 0.4, INK]],
  surprised: [[4, 2.75, 1, 1.5, INK], [7, 2.75, 1, 1.5, INK]],
  sorry: [[4, 4, 1, 0.6, INK], [7, 4, 1, 0.6, INK]],
}
const MOUTH: Record<Pose, R[]> = {
  idle: [[5, 5, 2, 0.4, INK]],
  talk: [[5, 4.75, 2, 0.9, INK]],
  celebrate: [[4.5, 4.6, 3, 1, INK]],
  sleep: [[5.5, 5, 1, 0.4, INK]],
  surprised: [[5.5, 4.5, 1, 1.2, INK]],
  sorry: [[5, 5.2, 2, 0.4, INK]],
}
const ARMS: Record<Pose, R[]> = {
  idle: [[1, 7, 1, 4, CLOAK], [10, 7, 1, 4, CLOAK]],
  talk: [[1, 7, 1, 4, CLOAK], [10, 4, 1, 4, CLOAK], [10, 3, 1, 1, SKIN]],
  celebrate: [[1, 2, 1, 5, CLOAK], [10, 2, 1, 5, CLOAK], [1, 1, 1, 1, SKIN], [10, 1, 1, 1, SKIN]],
  sleep: [[1, 8, 1, 4, CLOAK], [10, 8, 1, 4, CLOAK]],
  surprised: [[0, 5, 2, 1, CLOAK], [10, 5, 2, 1, CLOAK], [0, 4, 1, 1, SKIN], [11, 4, 1, 1, SKIN]],
  sorry: [[2, 7, 1, 4, CLOAK], [9, 7, 1, 4, CLOAK], [5, 11, 2, 1, SKIN]],
}

const rects = (rs: R[]) => rs.map(([x, y, w, h, f], i) => <rect key={i} x={x} y={y} width={w} height={h} fill={f} />)

type Say = { pose: Pose; text: string; source: string; date: string }

type Props = {
  asOf: string
  rows: StorySummary[]
  events: ReplayEvent[] | 'loading' | 'error'
  trends: TrendAlarm[] | 'loading' | 'error'
  onHide: () => void
}

export default function Mascot({ asOf, rows, events, trends, onHide }: Props) {
  const { t, lang } = useT()

  // how many top-20 ids are new since the previous replayed day; updated during render (React's
  // "adjust state when a prop changes" pattern) so no effect is needed
  const [seen, setSeen] = useState({ rows, asOf, ids: new Set(rows.slice(0, 20).map((r) => r.id)), fresh: null as number | null })
  if (seen.rows !== rows) {
    const top = rows.slice(0, 20)
    const fresh = seen.asOf !== asOf && seen.ids.size > 0 ? top.filter((r) => !seen.ids.has(r.id)).length : seen.fresh
    setSeen({ rows, asOf, ids: new Set(top.map((r) => r.id)), fresh })
  }

  const say = ((): Say | null => {
    const recent = typeof events === 'object' ? events.filter((e) => e.kev_date <= asOf && daysBetween(e.kev_date, asOf) < BANNER_DAYS) : []
    const e = recent[recent.length - 1]
    if (e) {
      return e.lead_days === null
        ? { pose: 'sorry', text: fill(t('mascot.missed'), { cve: e.cve_id, date: day(e.kev_date, lang) }), source: 'CISA KEV', date: e.kev_date }
        : { pose: 'celebrate', text: fill(t('mascot.flagged'), { cve: e.cve_id, days: e.lead_days }), source: 'CISA KEV', date: e.kev_date }
    }
    const burst = typeof trends === 'object' ? [...trends].sort((a, b) => b.since.localeCompare(a.since))[0] : undefined
    if (burst && daysBetween(burst.since, asOf) < BANNER_DAYS) {
      return { pose: 'surprised', text: fill(t('mascot.burst'), { key: burst.key, stat: burst.statistic }), source: 'RASSAD', date: burst.since }
    }
    if (seen.fresh === 0) return { pose: 'sleep', text: t('mascot.quiet'), source: 'RASSAD', date: asOf }
    const top = rows[0]
    return top ? { pose: 'talk', text: fill(t('mascot.top'), { title: top.title }), source: 'RASSAD', date: asOf } : null
  })()
  const pose: Pose = say?.pose ?? 'idle'

  return (
    <aside className={`mascot mascot--${pose} pointer-events-none fixed right-4 bottom-2 left-4 z-40 h-0`} aria-label={t('mascot.aria')}>
      <div className="mascot__walker group/walker pointer-events-auto absolute bottom-0 left-0 w-12">
        {say && (
          <p
            className="mascot__bubble absolute bottom-20 left-0 m-0 flex w-max max-w-[min(280px,70vw)] flex-col gap-0.75 rounded-[12px_12px_12px_3px] border border-solid bg-navy px-3 py-2.25 text-[12.5px] leading-[1.4] text-ice shadow-[0_10px_30px_rgb(0_0_0/0.35)]"
            aria-live="polite"
          >
            <span>{say.text}</span>
            <span className="mono small muted">
              {say.source} · {day(say.date, lang)}
            </span>
          </p>
        )}
        <svg className="mascot__sprite block overflow-visible [filter:drop-shadow(0_4px_10px_rgb(52_209_191/0.25))]" viewBox="0 -2 12 18" width={48} height={72} aria-hidden="true" shapeRendering="crispEdges">
          {rects(HOOD)}
          {rects(FACE)}
          {rects(EYES[pose])}
          <g className="mascot__mouth">{rects(MOUTH[pose])}</g>
          {rects(BODY)}
          {rects(ARMS[pose])}
          <g className="mascot__leg mascot__leg--l">{rects(LEG_L)}</g>
          <g className="mascot__leg mascot__leg--r">{rects(LEG_R)}</g>
          {pose === 'sleep' && (
            <text x="9.5" y="0" className="mascot__z" fill={TEAL}>
              z
            </text>
          )}
        </svg>
        <button type="button" className="absolute bottom-15 left-10 size-5 cursor-pointer rounded-[50%] border border-line bg-navy text-[13px] leading-none text-ice-2 opacity-0 [transition:opacity_0.2s] group-focus-within/walker:opacity-100 group-hover/walker:opacity-100" onClick={onHide} aria-label={t('mascot.hide')} title={t('mascot.hide')}>
          ×
        </button>
      </div>
    </aside>
  )
}
