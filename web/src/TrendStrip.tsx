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
    <div className="trends" aria-label={t('trends.aria')}>
      <span className="kicker">{t('trends.kicker')}</span>
      {shown.length === 0 ? (
        <span className="muted small">{t(aiOnly ? 'trends.none_ai' : 'trends.none')}</span>
      ) : (
        <ul>
          {shown.map((a) => (
            <li key={`${a.kind}:${a.key}`} className={AI_FAMILIES.has(a.key) ? 'is-ai' : undefined}>
              <span className="trends__key">{a.key}</span>
              <span className="mono trends__stat">×{a.statistic}</span>
              <span className="muted small">{fill(t('trends.since'), { date: day(a.since, lang) })}</span>
            </li>
          ))}
          {all.length > MAX && <li className="trends__more muted small">{fill(t('trends.more'), { n: all.length - MAX })}</li>}
        </ul>
      )}
    </div>
  )
}
