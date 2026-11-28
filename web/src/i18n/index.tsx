import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import en from './en.json'
import fr from './fr.json'

type Lang = 'en' | 'fr'
const DICTS: Record<Lang, Record<string, string>> = { en, fr }
const KEY = 'lang'

function initialLang(): Lang {
  try {
    return localStorage.getItem(KEY) === 'fr' ? 'fr' : 'en'
  } catch {
    return 'en' // storage blocked (private mode)
  }
}

type I18n = {
  t: (key: string, fallback?: string) => string
  lang: Lang
  setLang: (l: Lang) => void
}
const Ctx = createContext<I18n | null>(null)

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initialLang)
  const setLang = (l: Lang) => {
    setLangState(l)
    try {
      localStorage.setItem(KEY, l)
    } catch {
      /* not persisted; the toggle still works for this session */
    }
  }
  // the whole document follows the toggle: screen readers and search read <html lang> (#27)
  useEffect(() => {
    document.documentElement.lang = lang
    document.title = DICTS[lang]['app.title']
  }, [lang])
  // a missing key renders as the fallback, or as itself so gaps are visible
  const t = (key: string, fallback?: string) => DICTS[lang][key] ?? fallback ?? key
  return <Ctx.Provider value={{ t, lang, setLang }}>{children}</Ctx.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useT(): I18n {
  const v = useContext(Ctx)
  if (!v) throw new Error('useT must be used inside I18nProvider')
  return v
}
