import { useEffect, useState } from 'react'
import { useT } from './i18n'

type Profile = { id: string; name: string }

export default function App() {
  const { t, lang, setLang } = useT()
  const [profiles, setProfiles] = useState<Profile[] | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    fetch('/api/profiles')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setProfiles)
      .catch(() => setFailed(true))
  }, [])

  return (
    <main lang={lang}>
      <header>
        <h1>{t('app.title')}</h1>
        <p>{t('app.tagline')}</p>
        <button type="button" onClick={() => setLang(lang === 'en' ? 'fr' : 'en')}>
          {t('lang.toggle')}
        </button>
      </header>
      <section>
        <h2>{t('profiles.heading')}</h2>
        {failed ? (
          <p role="alert">{t('profiles.error')}</p>
        ) : profiles === null ? (
          <p>{t('profiles.loading')}</p>
        ) : (
          <ul>
            {profiles.map((p) => (
              // presets are translated; profiles posted by users show their own name
              <li key={p.id}>{t(`profile.${p.id}`, p.name)}</li>
            ))}
          </ul>
        )}
      </section>
    </main>
  )
}
