import type { Criticality, ReasonCode, StoryDetail, StoryItem, StorySummary } from './api'
import { day, daysBetween, fill, num, score } from './format'
import { useT } from './i18n'
import Brief from './Brief'

type Detail = StoryDetail | 'loading' | 'error' | 'none'

const SEC = 'grid gap-3.5'
const H3 = 'flex items-baseline gap-2.5 text-[15px] [font-weight:560] text-ice'
const N = '[font:500_12px_var(--font-mono)] text-teal'
const LIST = 'm-0 list-none p-0'
// the signature: the score assembles left to right; --i staggers each factor
const FACTOR =
  'relative grid gap-2 rounded-2xl border px-4 pt-3.5 pb-4 [animation:settle_0.7s_var(--ease-out-expo)_calc(var(--i)*110ms)_both]'
const DOT: Record<StoryItem['kind'], string> = {
  cve: 'border-ice bg-ground',
  advisory: 'border-teal bg-ground',
  poc: 'border-amber bg-ground',
  kev: 'border-red bg-red',
}

type Props = {
  story: StorySummary
  detail: Detail
  criticality: Record<string, Criticality>
  onClose: () => void
  onRetry: () => void
  asOf: string
}

export default function StoryPanel({ story, detail, criticality, onClose, onRetry, asOf }: Props) {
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
    <article className="grid gap-7.5 p-[clamp(20px,2.6vw,34px)]" aria-labelledby="panel-title">
      <button type="button" className="hidden max-[1023px]:sticky max-[1023px]:top-3 max-[1023px]:z-2 max-[1023px]:inline-flex max-[1023px]:cursor-pointer max-[1023px]:[justify-self:start] max-[1023px]:rounded-full max-[1023px]:border max-[1023px]:border-line max-[1023px]:bg-[rgb(16_38_63/0.95)] max-[1023px]:px-3.5 max-[1023px]:py-1.5" onClick={onClose}>
        ← {t('panel.back')}
      </button>
      <header className="grid gap-2">
        <p className="kicker">{t('panel.kicker')}</p>
        <h2 id="panel-title" aria-live="polite" className="max-w-[28ch] text-[clamp(24px,2.6vw,34px)] leading-[1.15]">{story.title}</h2>
        {story.title !== story.id && <p className="mono muted">{story.id}</p>}
      </header>

      {story.contested && (
        <p className="rounded-[14px] border border-[rgb(245_184_74/0.3)] bg-[rgb(245_184_74/0.08)] px-4 py-3 text-ice" role="note">
          <strong className="mr-1.5 text-amber">{t('badge.contested')}</strong> {t('panel.contested')}
        </p>
      )}

      <section className={SEC}>
        <h3 className={H3}><span className={N}>01</span>{t('panel.score')}</h3>
        <div className="grid grid-cols-[repeat(3,minmax(0,1fr))_minmax(0,1.1fr)] gap-2.5 max-[1023px]:grid-cols-[repeat(2,minmax(0,1fr))]" key={story.id}>
          {factors.map((f, i) => (
            <div className={`${FACTOR} border-line bg-[rgb(7_17_29/0.5)]`} key={f.key} style={{ ['--i' as string]: i }}>
              <span className="text-[12px] text-ice-2">{t(`score.${f.key}`)}</span>
              <span className="mono text-[clamp(22px,2.2vw,30px)] leading-none">{score(f.v)}</span>
              <span className="meter" aria-hidden="true"><span style={{ width: `${Math.min(1, f.v / f.max) * 100}%` }} /></span>
              <span className="absolute top-1/2 -right-2.5 z-1 [translate:50%_-50%] [font:400_16px_var(--font-mono)] text-ice-3 max-[1023px]:hidden" aria-hidden="true">{i < 2 ? '×' : '='}</span>
            </div>
          ))}
          <div className={`${FACTOR} border-[rgb(52_209_191/0.45)] bg-teal-soft`} style={{ ['--i' as string]: 3 }}>
            <span className="text-[12px] text-ice-2">{t('score.score')}</span>
            <span className="mono text-[clamp(28px,2.8vw,38px)] leading-none text-teal">{score(s.score)}</span>
          </div>
        </div>
        <p className="muted small">{t('panel.score_help')}</p>
      </section>

      <section className={SEC}>
        <h3 className={H3}><span className={N}>02</span>{t('panel.reasons')}</h3>
        {story.reasons.length === 0 ? (
          <p className="muted">{t('panel.no_reasons')}</p>
        ) : (
          <ol className={`${LIST} grid gap-2 [counter-reset:r]`}>
            {story.reasons.slice(0, 3).map((r) => (
              <li
                key={r.code}
                className="relative grid gap-1 rounded-[14px] bg-[rgb(7_17_29/0.4)] py-3 pr-4 pl-11.5 [counter-increment:r] before:absolute before:top-3 before:left-4 before:[font:500_13px_var(--font-mono)] before:text-teal before:content-[counter(r)]"
              >
                <span className={r.value === null ? 'text-ice-2 italic' : undefined}>{reasonText(r)}</span>
                <span className="mono text-[12px] text-ice-2">
                  {r.source} · {r.seen_on ? day(r.seen_on, lang) : t('unknown')}
                </span>
              </li>
            ))}
          </ol>
        )}
      </section>

      {story.matched_families.length > 0 && (
        <section className={SEC}>
          <h3 className={H3}><span className={N}>03</span>{t('panel.products')}</h3>
          <ul className={`${LIST} flex flex-wrap gap-2`}>
            {story.matched_families.map((f) => (
              <li key={f} className="grid rounded-[14px] border border-[rgb(52_209_191/0.25)] bg-[rgb(52_209_191/0.05)] px-3.5 py-2.5">
                <span>{f}</span>
                <span className="muted small">{criticality[f] ? t(`crit.${criticality[f]}`) : t('unknown')}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className={SEC}>
        <h3 className={H3}><span className={N}>04</span>{t('panel.timeline')}</h3>
        <Timeline detail={detail} onRetry={onRetry} />
      </section>

      <Brief
        key={story.id}
        storyId={story.id}
        asOf={asOf}
        className={SEC}
        heading={<h3 className={H3}><span className={N}>05</span>{t('brief.title')}</h3>}
      />

      {typeof detail === 'object' && (
        <section className={SEC}>
          <h3 className={H3}><span className={N}>06</span>{t('panel.links')}</h3>
          <ul className={`${LIST} grid gap-1.5 text-[13.5px]`}>
            {detail.members.map((m) => (
              <li key={m.id}>
                <a href={m.url} target="_blank" rel="noreferrer noopener" className="no-underline hover:[&_.mono]:underline">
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
        {t('timeline.error')} <button type="button" className="cursor-pointer border-0 bg-transparent p-0 text-teal underline" onClick={onRetry}>{t('action.retry')}</button>
      </p>
    )

  const first = detail.members[0]
  const cve = detail.members.find((m) => m.kind === 'cve')
  const lead = first && cve && first.kind !== 'cve' ? daysBetween(first.first_seen, cve.first_seen) : 0
  return (
    <>
      {lead > 0 && <p className="font-medium text-teal">{fill(t('timeline.lead'), { source: first.source, days: lead, other: cve!.source })}</p>}
      <ol className="m-0 grid list-none py-0 pr-0 pl-1.5">
        {detail.members.map((m) => (
          <li
            key={m.id}
            className="relative grid grid-cols-[14px_8.5em_1fr] items-baseline gap-3 py-2 before:absolute before:top-0 before:bottom-0 before:left-1 before:w-px before:bg-line before:content-[''] first:before:top-1/2 last:before:bottom-1/2 max-[520px]:grid-cols-[14px_1fr]"
          >
            <span className={`relative size-[9px] rounded-[50%] border-2 [translate:0_1px] ${DOT[m.kind]}`} aria-hidden="true" />
            <span className="mono text-[13px] text-ice-2">{day(m.first_seen, lang)}</span>
            <span className="max-[520px]:col-start-2">
              {t(`kind.${m.kind}`)} <span className="muted">· {m.source}</span>
            </span>
          </li>
        ))}
      </ol>
    </>
  )
}
