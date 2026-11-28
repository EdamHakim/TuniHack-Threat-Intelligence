import type { Asset, Criticality } from './api'
import { fill } from './format'
import { useT } from './i18n'

const CRITS: Criticality[] = ['internet-facing', 'internal', 'dev-only']

type Props = {
  families: string[]
  assets: Asset[]
  edited: boolean
  failed: boolean
  onChange: (assets: Asset[]) => void
  onReset: () => void
}

export default function WhatIf({ families, assets, edited, failed, onChange, onReset }: Props) {
  const { t } = useT()
  const crit = Object.fromEntries(assets.map((a) => [a.family, a.criticality])) as Record<string, Criticality>

  const toggle = (family: string) =>
    onChange(crit[family] ? assets.filter((a) => a.family !== family) : [...assets, { family, criticality: 'internal' }])
  const setCrit = (family: string, criticality: Criticality) =>
    onChange(assets.map((a) => (a.family === family ? { ...a, criticality } : a)))

  return (
    <section className="whatif" aria-label={t('whatif.aria')}>
      <div className="whatif__head">
        <p className="small">{fill(t('whatif.help'), { n: assets.length })}</p>
        {edited && (
          <button type="button" className="pill" onClick={onReset}>
            {t('whatif.reset')}
          </button>
        )}
      </div>
      {failed && <p className="small" role="alert">{t('whatif.error')}</p>}
      <ul className="whatif__grid">
        {families.map((f) => (
          <li key={f} className={`whatif__fam${crit[f] ? ' is-on' : ''}`}>
            <label>
              <input type="checkbox" checked={!!crit[f]} onChange={() => toggle(f)} />
              <span>{f}</span>
            </label>
            {crit[f] && (
              <select value={crit[f]} aria-label={fill(t('whatif.crit'), { family: f })} onChange={(e) => setCrit(f, e.target.value as Criticality)}>
                {CRITS.map((c) => (
                  <option key={c} value={c}>{t(`crit.${c}`)}</option>
                ))}
              </select>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
