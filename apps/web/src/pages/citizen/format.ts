import type { Lang } from '../../lib/api'
import { t } from '../../lib/i18n'

const LOCALE: Record<Lang, string> = { en: 'en-IN', kn: 'kn-IN', hi: 'hi-IN' }
export const fmt = (lang: Lang, iso?: string | null, withTime = true) =>
  iso ? new Date(iso).toLocaleString(LOCALE[lang], withTime ? { dateStyle: 'medium', timeStyle: 'short' } : { dateStyle: 'medium' }) : '—'

export const STATUS_TONE: Record<string, string> = {
  awaiting_info: 'bg-marigold/30 text-ink', resolved: 'bg-leaf/15 text-leaf', closed: 'bg-paper-deep text-ink-soft',
  rejected: 'bg-danger/10 text-danger', in_progress: 'bg-stamp/10 text-stamp', under_review: 'bg-stamp/10 text-stamp',
}
export const who = (lang: Lang, by: string) =>
  by === 'citizen' ? t(lang, 'g.by_citizen') : by === 'system' || by === 'chat' || !by ? t(lang, 'g.by_system') : by
