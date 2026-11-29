import { useState } from 'react'
import type { Asset, Profile } from './api'
import { useT } from './i18n'
import WhatIf from './WhatIf'

type Props = {
  presets: Profile[]
  families: string[]
  initial: Asset[] | null // null: first visit, start at the organisation type; otherwise edit the saved families
  onSave: (assets: Asset[]) => void
  onCancel?: () => void
  onReset?: () => void
}

const CARD = 'cursor-pointer rounded-[14px] border border-line bg-ice/3 px-4 py-3.5 text-left text-[14px] text-ice hover:border-[rgb(52_209_191/0.45)]'

export default function Setup({ presets, families, initial, onSave, onCancel, onReset }: Props) {
  const { t } = useT()
  const [assets, setAssets] = useState<Asset[] | null>(initial)
  const choose = (picked: Asset[]) => setAssets(picked.map((a) => ({ ...a })))

  return (
    <main className="mx-auto max-w-[1480px] px-[clamp(16px,3vw,40px)] pt-5.5 pb-10">
      <section className="bezel grid gap-3.5 px-5.5 py-5.5" aria-labelledby="setup-title">
        <h1 id="setup-title" className="text-[clamp(20px,2vw,25px)]">{t('setup.title')}</h1>
        {assets === null ? (
          <>
            <p className="m-0 text-ice-2">{t('setup.type')}</p>
            <div className="grid grid-cols-[repeat(auto-fill,minmax(220px,1fr))] gap-2.5">
              {presets.map((p) => (
                <button key={p.id} type="button" className={CARD} onClick={() => choose(p.assets)}>
                  {t(`profile.${p.id}`, p.name)}
                </button>
              ))}
              <button type="button" className={CARD} onClick={() => choose([])}>
                {t('setup.scratch')}
              </button>
            </div>
          </>
        ) : (
          <>
            <p className="m-0 text-ice-2">{t('setup.families')}</p>
            <WhatIf families={families} assets={assets} edited={false} failed={false} onChange={setAssets} onReset={() => {}} />
            <div className="flex flex-wrap gap-2">
              <button type="button" className="btn disabled:cursor-not-allowed disabled:opacity-50" disabled={assets.length === 0} onClick={() => onSave(assets)}>
                {t('setup.save')}
              </button>
              {initial === null && (
                <button type="button" className="pill" onClick={() => setAssets(null)}>
                  {t('setup.back')}
                </button>
              )}
              {onCancel && (
                <button type="button" className="pill" onClick={onCancel}>
                  {t('setup.cancel')}
                </button>
              )}
              {onReset && (
                <button type="button" className="pill" onClick={onReset}>
                  {t('setup.reset')}
                </button>
              )}
            </div>
          </>
        )}
      </section>
    </main>
  )
}
