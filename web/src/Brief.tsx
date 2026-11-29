import { useEffect, useRef, useState } from 'react'
import { getJson, postJson, type StoryBrief } from './api'
import { day } from './format'
import { useT } from './i18n'

type Props = { storyId: string; asOf: string; className: string; heading: React.ReactNode }
type State = StoryBrief | 'idle' | 'loading' | 'error'

// F15: written only when the reader asks, from the story's texts as of the day; never ranks
export default function Brief({ storyId, asOf, className, heading }: Props) {
  const { t, lang } = useT()
  const [enabled, setEnabled] = useState<boolean | null>(null)
  const [state, setState] = useState<State>('idle')
  const asked = useRef(0) // bumps on every request and every story/day/language change

  useEffect(() => {
    getJson<{ enabled: boolean }>('/ask/status').then((r) => setEnabled(r.enabled)).catch(() => setEnabled(false))
  }, [])
  useEffect(() => {
    const id = ++asked.current
    setState('idle')
    // no LLM key: a brief saved earlier is still served (no LLM call), so the demo works offline
    if (enabled === false)
      postJson<StoryBrief>(`/stories/${encodeURIComponent(storyId)}/brief`, { as_of: asOf, lang })
        .then((r) => id === asked.current && r.grounded && setState(r))
        .catch(() => {})
  }, [storyId, asOf, lang, enabled])

  if (!enabled && typeof state !== 'object') return null

  const write = () => {
    if (state === 'loading') return
    setState('loading')
    const id = ++asked.current
    postJson<StoryBrief>(`/stories/${encodeURIComponent(storyId)}/brief`, { as_of: asOf, lang })
      .then((r) => id === asked.current && setState(r))
      .catch(() => id === asked.current && setState('error'))
  }

  return (
    <section className={className}>
      {heading}
      <p className="muted small m-0">{t('brief.note')}</p>
      {typeof state !== 'object' && (
        <button type="button" className="btn justify-self-start" onClick={write} disabled={state === 'loading'}>
          {state === 'loading' ? t('brief.loading') : t('brief.button')}
        </button>
      )}
      <div aria-live="polite">
        {state === 'error' && <p className="small m-0" role="alert">{t('brief.error')}</p>}
        {typeof state === 'object' && !state.grounded && <p className="muted m-0">{t('brief.fallback')}</p>}
        {typeof state === 'object' && state.grounded && (
          <div className="grid gap-2">
            <p className="kicker m-0">{t('brief.label')}</p>
            {/* the LLM's own words, shown as plain text (never HTML) */}
            {state.sentences.map((s, i) => (
              <p key={i} className="m-0 text-ice">
                {s.text} <span className="muted small">· {s.source} · {day(s.date, lang)}</span>
              </p>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}
