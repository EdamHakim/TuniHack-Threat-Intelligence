import { useEffect, useRef, type KeyboardEvent } from 'react'
import type { StorySummary } from './api'
import { num, score } from './format'
import { useT } from './i18n'

type Props = {
  rows: StorySummary[]
  selected: string | null
  onSelect: (id: string, open: boolean) => void
  muted?: boolean
  // hindsight marks for the CVSS comparison: ids CISA confirmed within the label window
  later?: Set<string>
  label?: string
  idPrefix?: string
}

const STEP: Record<string, number> = { ArrowDown: 1, j: 1, ArrowUp: -1, k: -1 }
const CHIP = 'whitespace-nowrap rounded-full border px-2.25 py-0.5 text-[11.5px]'
const TONE = {
  plain: 'border-line bg-ice/3 text-ice-2',
  teal: 'border-[rgb(52_209_191/0.35)] bg-ice/3 text-teal',
  amber: 'border-[rgb(245_184_74/0.35)] bg-ice/3 text-amber',
  red: 'border-[rgb(255_107_107/0.4)] bg-[rgb(255_107_107/0.06)] text-red',
}
// the selected row's gradient replaces the hover tint, as the old background shorthand did
const ROW =
  'group grid cursor-pointer grid-cols-[2.4em_minmax(0,1fr)_auto] items-center gap-3 rounded-2xl border border-transparent px-3.5 py-3 [transition:background_0.25s_var(--ease-out-expo),border-color_0.25s,opacity_0.25s] hover:not-aria-selected:bg-ice/3 aria-selected:border-[rgb(52_209_191/0.4)] aria-selected:bg-[linear-gradient(90deg,var(--color-teal-soft),rgb(52_209_191/0.03))] aria-selected:shadow-[0_8px_28px_-12px_rgb(52_209_191/0.35)]'

export default function RankList({ rows, selected, onSelect, muted, later, label, idPrefix = 'row' }: Props) {
  const { t } = useT()
  const listRef = useRef<HTMLUListElement>(null)

  useEffect(() => {
    listRef.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' })
  }, [selected])

  const top = Math.max(...rows.map((r) => r.score.score), 1e-9) // meters are relative to the list's top score

  const onKey = (e: KeyboardEvent) => {
    const i = rows.findIndex((r) => r.id === selected)
    let next = -1
    if (e.key in STEP) next = Math.min(rows.length - 1, Math.max(0, i + STEP[e.key]))
    else if (e.key === 'Home') next = 0
    else if (e.key === 'End') next = rows.length - 1
    else if (e.key === 'Enter' && i >= 0) return onSelect(rows[i].id, true)
    if (next < 0) return
    e.preventDefault()
    onSelect(rows[next].id, false)
  }

  return (
    <ul
      ref={listRef}
      className="rank"
      role="listbox"
      tabIndex={0}
      aria-label={label ?? t('list.aria')}
      aria-activedescendant={selected ? `${idPrefix}-${selected}` : undefined}
      onKeyDown={onKey}
    >
      {rows.map((r, i) => (
        <li
          key={r.id}
          id={`${idPrefix}-${r.id}`}
          role="option"
          aria-selected={r.id === selected}
          className={muted ? `${ROW} opacity-72 aria-selected:opacity-100` : ROW}
          onClick={() => onSelect(r.id, true)}
        >
          <span className="font-mono text-[20px] leading-none font-medium text-ice-3 tabular-nums group-aria-selected:text-teal">{String(i + 1).padStart(2, '0')}</span>
          <div className="grid min-w-0 gap-1.5">
            <span className="line-clamp-2 [font-weight:520]">{r.title}</span>
            <div className="flex flex-wrap items-center gap-1.25">
              {r.title !== r.id && <span className="mono mr-0.75 text-[12px] text-ice-2">{r.id}</span>}
              {r.matched_families.map((f) => (
                <span key={f} className={`${CHIP} ${TONE.plain}`}>{f}</span>
              ))}
              {r.emerging && <span className={`${CHIP} ${TONE.teal}`}>{t('badge.emerging')}</span>}
              {r.contested && <span className={`${CHIP} ${TONE.amber}`}>{t('badge.contested')}</span>}
              {later?.has(r.id) && <span className={`${CHIP} ${TONE.red}`}>{t('badge.later')}</span>}
            </div>
          </div>
          <div className="grid justify-items-end gap-1.25 text-[14px]" aria-label={`${t('score.score')} ${num(r.score.score)}`}>
            <span className="mono">{score(r.score.score)}</span>
            <span className="meter w-14" aria-hidden="true">
              <span style={{ width: `${(r.score.score / top) * 100}%` }} />
            </span>
          </div>
        </li>
      ))}
    </ul>
  )
}
