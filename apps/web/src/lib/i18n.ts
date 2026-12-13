import en from '../i18n/en.json'
import hi from '../i18n/hi.json'
import kn from '../i18n/kn.json'
import type { Lang } from './api'

const dict: Record<Lang, Record<string, string>> = { en, hi, kn }
export const t = (lang: Lang, key: string) => dict[lang]?.[key] ?? dict.en[key] ?? key
export const LANGS: { code: Lang; label: string }[] = [
  { code: 'kn', label: 'ಕನ್ನಡ' }, { code: 'hi', label: 'हिंदी' }, { code: 'en', label: 'English' },
]
