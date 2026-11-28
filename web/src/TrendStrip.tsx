import { AI_FAMILIES, type TrendAlarm } from './api'
import { day, fill } from './format'
import { useT } from './i18n'

const MAX = 4 // strongest bursts; the rest is a count, so the strip never clips

type Props = { alarms: TrendAlarm[] | 'loading' | 'error'; aiOnly: boolean }

// burst alarms for the replayed day: what is suddenly getting more new CVEs than usual
export default function TrendStrip({ alarms, aiOnly }: Props) {
  const { t, lang } = useT()
  if (typeof alarms !== 'object') return null
  const all = aiOnly ? alarms.filter((a) => a.kind === 'family' && AI_FAMILIES.has(a.key)) : alarms
  const shown = [...all].sort((a, b) => b.statistic - a.statistic).slice(0, MAX)
  return (
    <div className="mt-1 flex min-w-0 items-center gap-2.5" aria-label={t('trends.aria')}>
      <span className="kicker">{t('trends.kicker')}</span>
      {shown.length === 0 ? (
        <span className="muted small">{t(aiOnly ? 'trends.none_ai' : 'trends.none')}</span>
      ) : (
        <ul className="m-0 flex min-w-0 list-none flex-wrap gap-1.5 px-0 pt-0 pb-0.5">
          {shown.map((a) => (
            <li
              key={`${a.kind}:${a.key}`}
              className={`inline-flex items-baseline gap-1.5 whitespace-nowrap rounded-full py-0.75 text-[12.5px] border px-2.5 ${AI_FAMILIES.has(a.key) ? 'border-[rgb(52_209_191/0.4)] bg-[rgb(52_209_191/0.07)]' : 'border-[rgb(245_184_74/0.3)] bg-[rgb(245_184_74/0.06)]'}`}
            >
              <span>{a.key}</span>
              <span className={`mono text-[12px] ${AI_FAMILIES.has(a.key) ? 'text-teal' : 'text-amber'}`}>×{a.statistic}</span>
              <span className="muted small">{fill(t('trends.since'), { date: day(a.since, lang) })}</span>
            </li>
          ))}
          {all.length > MAX && <li className="inline-flex items-baseline gap-1.5 whitespace-nowrap rounded-full py-0.75 text-[12.5px] muted border-0 px-1">{fill(t('trends.more'), { n: all.length - MAX })}</li>}
        </ul>
      )}
    </div>
  )
}
