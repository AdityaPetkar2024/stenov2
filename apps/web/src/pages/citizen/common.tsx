import type { Lang } from '../../lib/api'
import { t } from '../../lib/i18n'
import { STATUS_TONE } from './format'

export function StatusPill({ lang, status }: { lang: Lang; status: string }) {
  return <span className={`inline-flex rounded-full px-2.5 py-0.5 text-sm font-bold ${STATUS_TONE[status] ?? 'bg-sheet text-ink'}`}
    data-testid="status-pill" data-status={status}>{t(lang, `st.${status}`)}</span>
}
export function Loading({ lang }: { lang: Lang }) {
  return <div className="mt-6 space-y-3" aria-label={t(lang, 'g.loading')}>{[0, 1, 2].map((i) => <div key={i} className="skeleton h-24" />)}</div>
}
export function Empty({ text, icon }: { text: string; icon: string }) {
  return <div className="mt-6 rounded-2xl border-2 border-dashed border-rule p-8 text-center" data-testid="empty">
    <div className="text-4xl" aria-hidden>{icon}</div><p className="mt-2 text-lg text-ink-soft">{text}</p></div>
}
export function ErrorBox({ lang }: { lang: Lang }) {
  return <p className="mt-6 rounded-2xl bg-danger/10 p-4 font-semibold text-danger" role="alert">{t(lang, 'g.error')}</p>
}
