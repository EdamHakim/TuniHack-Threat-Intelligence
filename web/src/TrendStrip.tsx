import { AI_FAMILIES, type TrendAlarm } from './api'
import { day, fill } from './format'
import { useT } from './i18n'

type Props = { alarms: TrendAlarm[] | 'loading' | 'error'; aiOnly: boolean }

// burst alarms for the replayed day: what is suddenly getting more new CVEs than usual
export default function TrendStrip({ alarms, aiOnly }: Props) {
  const { t, lang } = useT()
  if (typeof alarms !== 'object') return null
  const shown = aiOnly ? alarms.filter((a) => a.kind === 'family' && AI_FAMILIES.has(a.key)) : alarms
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
        </ul>
      )}
    </div>
  )
}
