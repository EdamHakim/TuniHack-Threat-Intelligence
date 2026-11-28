import type { Criticality, ReasonCode, StoryDetail, StorySummary } from './api'
import { day, daysBetween, fill, num } from './format'
import { useT } from './i18n'

type Detail = StoryDetail | 'loading' | 'error' | 'none'

type Props = {
  story: StorySummary
  detail: Detail
  criticality: Record<string, Criticality>
  onClose: () => void
  onRetry: () => void
}

export default function StoryPanel({ story, detail, criticality, onClose, onRetry }: Props) {
  const { t, lang } = useT()
  const s = story.score
  const factors = [
    { key: 'likelihood', v: s.likelihood, max: 1 },
    { key: 'relevance', v: s.relevance, max: 1 },
    { key: 'momentum', v: s.momentum, max: 1.5 },
  ]

  const reasonText = (r: ReasonCode) => {
    const value = r.value === null ? t('unknown') : typeof r.value === 'number' ? num(r.value) : t(`value.${r.value}`, r.value)
    const tpl = t(`reason.${r.code}`, t('reason._fallback'))
    return fill(tpl, { value, code: r.code })
  }

  return (
    <article className="panel__inner" aria-labelledby="panel-title">
      <button type="button" className="panel__back" onClick={onClose}>
        ← {t('panel.back')}
      </button>
      <header className="panel__head">
        <p className="kicker">{t('panel.kicker')}</p>
        <h2 id="panel-title" aria-live="polite">{story.title}</h2>
        {story.title !== story.id && <p className="mono muted">{story.id}</p>}
      </header>

      {story.contested && (
        <p className="contested" role="note">
          <strong>{t('badge.contested')}</strong> {t('panel.contested')}
        </p>
      )}

      <section className="sec">
        <h3><span className="sec__n">01</span>{t('panel.score')}</h3>
        <div className="equation" key={story.id}>
          {factors.map((f, i) => (
            <div className="factor" key={f.key} style={{ ['--i' as string]: i }}>
              <span className="factor__label">{t(`score.${f.key}`)}</span>
              <span className="factor__value mono">{f.v.toFixed(2)}</span>
              <span className="meter" aria-hidden="true"><span style={{ width: `${Math.min(1, f.v / f.max) * 100}%` }} /></span>
              <span className="op" aria-hidden="true">{i < 2 ? '×' : '='}</span>
            </div>
          ))}
          <div className="factor factor--total" style={{ ['--i' as string]: 3 }}>
            <span className="factor__label">{t('score.score')}</span>
            <span className="factor__value mono">{s.score.toFixed(2)}</span>
          </div>
        </div>
        <p className="muted small">{t('panel.score_help')}</p>
      </section>

      <section className="sec">
        <h3><span className="sec__n">02</span>{t('panel.reasons')}</h3>
        {story.reasons.length === 0 ? (
          <p className="muted">{t('panel.no_reasons')}</p>
        ) : (
          <ol className="reasons">
            {story.reasons.slice(0, 3).map((r) => (
              <li key={r.code} className={r.value === null ? 'is-unknown' : undefined}>
                <span>{reasonText(r)}</span>
                <span className="src mono">
                  {r.source} · {r.seen_on ? day(r.seen_on, lang) : t('unknown')}
                </span>
              </li>
            ))}
          </ol>
        )}
      </section>

      {story.matched_families.length > 0 && (
        <section className="sec">
          <h3><span className="sec__n">03</span>{t('panel.products')}</h3>
          <ul className="families">
            {story.matched_families.map((f) => (
              <li key={f}>
                <span>{f}</span>
                <span className="muted small">{criticality[f] ? t(`crit.${criticality[f]}`) : t('unknown')}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="sec">
        <h3><span className="sec__n">04</span>{t('panel.timeline')}</h3>
        <Timeline detail={detail} onRetry={onRetry} />
      </section>

      {typeof detail === 'object' && (
        <section className="sec">
          <h3><span className="sec__n">05</span>{t('panel.links')}</h3>
          <ul className="links">
            {detail.members.map((m) => (
              <li key={m.id}>
                <a href={m.url} target="_blank" rel="noreferrer noopener">
                  <span className="mono">{m.id}</span> <span className="muted">· {m.source}</span>
                </a>
                {m.kind === 'poc' && <span className="muted small"> {t('panel.poc_note')}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}
    </article>
  )
}

function Timeline({ detail, onRetry }: { detail: Detail; onRetry: () => void }) {
  const { t, lang } = useT()
  if (detail === 'none') return <p className="muted">{t('timeline.none')}</p>
  if (detail === 'loading') return <div className="skeleton skeleton--block" aria-busy="true" />
  if (detail === 'error')
    return (
      <p role="alert">
        {t('timeline.error')} <button type="button" className="link" onClick={onRetry}>{t('action.retry')}</button>
      </p>
    )

  const first = detail.members[0]
  const cve = detail.members.find((m) => m.kind === 'cve')
  const lead = first && cve && first.kind !== 'cve' ? daysBetween(first.first_seen, cve.first_seen) : 0
  return (
    <>
      {lead > 0 && <p className="lead">{fill(t('timeline.lead'), { source: first.source, days: lead, other: cve!.source })}</p>}
      <ol className="timeline">
        {detail.members.map((m) => (
          <li key={m.id} className={`tl tl--${m.kind}`}>
            <span className="tl__dot" aria-hidden="true" />
            <span className="tl__date mono">{day(m.first_seen, lang)}</span>
            <span className="tl__what">
              {t(`kind.${m.kind}`)} <span className="muted">· {m.source}</span>
            </span>
          </li>
        ))}
      </ol>
    </>
  )
}
