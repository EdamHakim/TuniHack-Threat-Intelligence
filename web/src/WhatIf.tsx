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
    <section className="mt-1.5 rounded-[14px] border border-line bg-ice/2 px-3.5 py-3" aria-label={t('whatif.aria')}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="small m-0 text-ice-2">{fill(t('whatif.help'), { n: assets.length })}</p>
        {edited && (
          <button type="button" className="pill" onClick={onReset}>
            {t('whatif.reset')}
          </button>
        )}
      </div>
      {failed && <p className="small" role="alert">{t('whatif.error')}</p>}
      <ul className="mx-0 mt-2.5 mb-0 grid list-none grid-cols-[repeat(auto-fill,minmax(235px,1fr))] gap-1.5 p-0">
        {families.map((f) => (
          <li
            key={f}
            className={`flex min-h-8.5 items-center justify-between gap-1.5 rounded-[10px] border py-0.5 pr-1 pl-2.5 text-[12.5px] ${crit[f] ? 'border-[rgb(52_209_191/0.4)] bg-teal-soft text-ice' : 'border-transparent text-ice-2'}`}
          >
            <label className="inline-flex min-w-0 cursor-pointer items-center gap-2">
              <input className="accent-teal" type="checkbox" checked={!!crit[f]} onChange={() => toggle(f)} />
              <span className="truncate">{f}</span>
            </label>
            {crit[f] && (
              <select className="max-w-26 flex-none text-[11.5px]" value={crit[f]} aria-label={fill(t('whatif.crit'), { family: f })} onChange={(e) => setCrit(f, e.target.value as Criticality)}>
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
