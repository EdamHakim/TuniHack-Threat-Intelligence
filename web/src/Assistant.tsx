import { useEffect, useRef, useState } from 'react'
import { getJson, postJson, type AskResponse } from './api'
import { useT } from './i18n'

type Props = {
  profileId: string | null
  asOf: string
  rankedIds: Set<string>
  open: boolean
  onOpen: () => void
  onClose: () => void
  onAvailable?: (on: boolean) => void
  onSelect: (id: string) => void
}
type State = AskResponse | 'idle' | 'loading' | 'error'

// F10: floating right-side chat; open/close like the watchman
export default function Assistant({ profileId, asOf, rankedIds, open, onOpen, onClose, onAvailable, onSelect }: Props) {
  const { t } = useT()
  const [enabled, setEnabled] = useState(false)
  const [question, setQuestion] = useState('')
  const [state, setState] = useState<State>('idle')
  const asked = useRef(0)
  const reply = useRef<HTMLDivElement>(null)

  useEffect(() => {
    getJson<{ enabled: boolean }>('/ask/status')
      .then((r) => {
        setEnabled(r.enabled)
        onAvailable?.(r.enabled)
      })
      .catch(() => {
        setEnabled(false)
        onAvailable?.(false)
      })
  }, [onAvailable])

  useEffect(() => {
    asked.current += 1
    setState('idle')
  }, [profileId, asOf])

  useEffect(() => {
    if (typeof state === 'object' && state.grounded) reply.current?.scrollTo({ top: 0, behavior: 'smooth' })
  }, [state])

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
    <div className="pointer-events-none fixed right-4 bottom-4 z-30 flex flex-col items-end gap-3 max-[520px]:right-3 max-[520px]:bottom-3">
      {open && (
        <section
          className="pointer-events-auto flex w-[min(380px,calc(100vw-1.5rem))] max-h-[min(72vh,640px)] flex-col overflow-hidden rounded-[22px] border border-line bg-[rgb(10_22_36/0.94)] shadow-[0_24px_60px_-20px_rgb(0_0_0/0.85),0_0_0_1px_rgb(52_209_191/0.12)] backdrop-blur-[16px]"
          aria-labelledby="ask-title"
        >
          <header className="grid shrink-0 grid-cols-[1fr_auto] items-start gap-2 border-b border-line px-4 pt-3.5 pb-3">
            <div className="grid gap-1">
              <p className="kicker m-0">{t('ask.kicker')}</p>
              <h2 id="ask-title" className="m-0 text-[17px] leading-tight">
                {t('ask.title')}
              </h2>
              <p className="muted small m-0 line-clamp-2">{t('ask.note')}</p>
            </div>
            <button
              type="button"
              className="inline-flex size-9 shrink-0 cursor-pointer items-center justify-center rounded-full border border-line bg-ice/5 text-ice-2 hover:border-teal hover:text-teal"
              aria-label={t('ask.hide')}
              onClick={onClose}
            >
              <span aria-hidden="true" className="text-[18px] leading-none">
                ×
              </span>
            </button>
          </header>

          <div ref={reply} className="min-h-0 flex-1 overflow-y-auto px-4 py-3" aria-live="polite">
            {state === 'idle' && <p className="muted small m-0">{t('ask.idle')}</p>}
            {state === 'loading' && <p className="muted small m-0">{t('ask.loading')}</p>}
            {state === 'error' && (
              <p className="small m-0" role="alert">
                {t('ask.error')}
              </p>
            )}
            {typeof state === 'object' && !state.grounded && <p className="muted m-0">{t('ask.unknown')}</p>}
            {typeof state === 'object' && state.grounded && (
              <div className="grid gap-3">
                <p className="m-0 whitespace-pre-line text-[13.5px] leading-relaxed text-ice">{state.answer}</p>
                <div className="grid gap-1.5">
                  <p className="small m-0 text-ice-2">{t('ask.sources')}</p>
                  <div className="flex flex-wrap gap-1.5">
                    {state.story_ids.map((id) =>
                      id === 'EVIDENCE' ? (
                        <span key={id} className="pill">
                          {t('ask.evidence')}
                        </span>
                      ) : rankedIds.has(id) ? (
                        <button key={id} type="button" className="pill mono" onClick={() => onSelect(id)}>
                          {id}
                        </button>
                      ) : (
                        <span key={id} className="pill mono">
                          {id}
                        </span>
                      ),
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>

          <form className="grid shrink-0 gap-2 border-t border-line px-3.5 py-3" onSubmit={ask}>
            <label className="min-w-0">
              <span className="sr-only">{t('ask.label')}</span>
              <textarea
                className="min-h-16 w-full resize-none rounded-[14px] border border-line bg-ice/3 px-3.5 py-2.5 text-[13.5px] text-ice placeholder:text-ice-3"
                value={question}
                maxLength={500}
                rows={2}
                placeholder={t('ask.placeholder')}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault()
                    e.currentTarget.form?.requestSubmit()
                  }
                }}
              />
            </label>
            <button type="submit" className="btn w-full justify-center" disabled={!question.trim() || state === 'loading'}>
              {state === 'loading' ? t('ask.loading') : t('ask.submit')}
            </button>
          </form>
        </section>
      )}

      <button
        type="button"
        className={`pointer-events-auto inline-flex size-14 cursor-pointer items-center justify-center rounded-full border shadow-[0_12px_40px_-10px_rgb(0_0_0/0.8)] transition-[transform,background,border-color,color] duration-200 ease-[ease] hover:scale-[1.04] ${
          open
            ? 'border-line bg-[rgb(10_22_36/0.95)] text-ice-2 hover:border-teal hover:text-teal'
            : 'border-transparent bg-teal text-[#052421] hover:bg-[#5ee0d1]'
        }`}
        aria-pressed={open}
        aria-label={open ? t('ask.hide') : t('ask.toggle')}
        onClick={() => (open ? onClose() : onOpen())}
      >
        {open ? (
          <span aria-hidden="true" className="text-[22px] leading-none">
            ⌄
          </span>
        ) : (
          <span aria-hidden="true" className="text-[13px] font-bold tracking-[0.04em]">
            AI
          </span>
        )}
      </button>
    </div>
  )
}
