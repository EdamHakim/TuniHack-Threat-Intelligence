import { useEffect, useRef, useState } from 'react'
import { getJson, postJson, type AskResponse } from './api'
import { useT } from './i18n'

type Props = {
  profileId: string | null
  asOf: string
  rankedIds: Set<string>
  onSelect: (id: string) => void
}
type State = AskResponse | 'idle' | 'loading' | 'error'

// F10: answers only from the ranked list on screen; the backend blocks uncited answers
export default function Assistant({ profileId, asOf, rankedIds, onSelect }: Props) {
  const { t } = useT()
  const [enabled, setEnabled] = useState(false)
  const [question, setQuestion] = useState('')
  const [state, setState] = useState<State>('idle')
  const asked = useRef(0) // bumps on every question and every day/profile change; older replies are dropped

  useEffect(() => {
    // no LLM key, or the API is down: the panel stays hidden and nothing else changes
    getJson<{ enabled: boolean }>('/ask/status').then((r) => setEnabled(r.enabled)).catch(() => setEnabled(false))
  }, [])
  // an answer is about one day's list; a new day or profile makes it stale
  useEffect(() => {
    asked.current += 1
    setState('idle')
  }, [profileId, asOf])

  if (!enabled) return null

  const ask = (e: React.FormEvent) => {
    e.preventDefault()
    const q = question.trim()
    if (!q || state === 'loading') return
    setState('loading')
    const id = ++asked.current
    postJson<AskResponse>('/ask', { question: q, profile: profileId || null, as_of: asOf })
      .then((r) => id === asked.current && setState(r))
      .catch(() => id === asked.current && setState('error'))
  }

  return (
    <section className="bezel mx-auto mt-4.5 max-w-[1480px]" aria-labelledby="ask-title">
      {/* one inner surface: .bezel paints each direct child as a panel */}
      <div className="grid gap-3 px-5.5 py-4.5">
        <div className="grid gap-1">
          <p className="kicker">{t('ask.kicker')}</p>
          <h2 id="ask-title" className="text-[clamp(18px,1.8vw,22px)]">{t('ask.title')}</h2>
          <p className="muted small m-0">{t('ask.note')}</p>
        </div>
        <form className="flex flex-wrap gap-2" onSubmit={ask}>
          <label className="min-w-0 flex-[1_1_320px]">
            <span className="sr-only">{t('ask.label')}</span>
            <input
              className="w-full rounded-full border border-line bg-ice/3 px-4 py-2.5 text-[14px] text-ice placeholder:text-ice-3"
              value={question}
              maxLength={500}
              placeholder={t('ask.placeholder')}
              onChange={(e) => setQuestion(e.target.value)}
            />
          </label>
          <button type="submit" className="btn" disabled={!question.trim() || state === 'loading'}>
            {state === 'loading' ? t('ask.loading') : t('ask.submit')}
          </button>
        </form>
        <div aria-live="polite">
          {state === 'error' && <p className="small m-0" role="alert">{t('ask.error')}</p>}
          {typeof state === 'object' && !state.grounded && <p className="muted m-0">{t('ask.unknown')}</p>}
          {typeof state === 'object' && state.grounded && (
            <div className="grid gap-2.5">
              {/* the LLM's own words, shown as plain text (never HTML) */}
              <p className="m-0 whitespace-pre-line text-ice">{state.answer}</p>
              <p className="small m-0 flex flex-wrap items-center gap-1.5 text-ice-2">
                {t('ask.sources')}
                {state.story_ids.map((id) =>
                  id === 'EVIDENCE' ? (
                    <span key={id} className="pill">{t('ask.evidence')}</span>
                  ) : rankedIds.has(id) ? (
                    <button key={id} type="button" className="pill mono" onClick={() => onSelect(id)}>
                      {id}
                    </button>
                  ) : (
                    // a miss from the evidence: it has no story to open on this day
                    <span key={id} className="pill mono">{id}</span>
                  ),
                )}
              </p>
            </div>
          )}
        </div>
      </div>
    </section>
  )
}
