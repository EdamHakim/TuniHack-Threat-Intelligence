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
      className={`rank${muted ? ' rank--muted' : ''}`}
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
          className="row"
          onClick={() => onSelect(r.id, true)}
        >
          <span className="row__rank">{String(i + 1).padStart(2, '0')}</span>
          <div className="row__body">
            <span className="row__title">{r.title}</span>
            <div className="row__meta">
              {r.title !== r.id && <span className="mono row__id">{r.id}</span>}
              {r.matched_families.map((f) => (
                <span key={f} className="chip">{f}</span>
              ))}
              {r.emerging && <span className="chip chip--teal">{t('badge.emerging')}</span>}
              {r.contested && <span className="chip chip--amber">{t('badge.contested')}</span>}
              {later?.has(r.id) && <span className="chip chip--red">{t('badge.later')}</span>}
            </div>
          </div>
          <div className="row__score" aria-label={`${t('score.score')} ${num(r.score.score)}`}>
            <span className="mono">{score(r.score.score)}</span>
            <span className="meter" aria-hidden="true">
              <span style={{ width: `${(r.score.score / top) * 100}%` }} />
            </span>
          </div>
        </li>
      ))}
    </ul>
  )
}
