import { useEffect, useState } from 'react'
import type { Lang } from './api'

/** The app-wide language: picked once in the first-visit popup, kept in localStorage, changeable from any header. */
const KEY = 'steno.lang'
const CHOSEN = 'steno.lang_chosen'
const EVT = 'steno:lang'

export const getLang = (): Lang => ((localStorage.getItem(KEY) as Lang) || 'kn')
export const langChosen = () => localStorage.getItem(CHOSEN) === '1'
export function setLang(l: Lang) {
  localStorage.setItem(KEY, l)
  localStorage.setItem(CHOSEN, '1')
  document.documentElement.lang = l
  window.dispatchEvent(new CustomEvent(EVT, { detail: l }))
}

export function useLang(): [Lang, (l: Lang) => void] {
  const [l, set] = useState<Lang>(getLang())
  useEffect(() => {
    document.documentElement.lang = l
    const on = (e: Event) => set((e as CustomEvent<Lang>).detail)
    window.addEventListener(EVT, on)
    return () => window.removeEventListener(EVT, on)
  }, [l])
  return [l, setLang]
}

export function useLangChosen(): [boolean, () => void] {
  const [c, setC] = useState(langChosen())
  useEffect(() => {
    const on = () => setC(true)
    window.addEventListener(EVT, on)
    return () => window.removeEventListener(EVT, on)
  }, [])
  return [c, () => setC(true)]
}
