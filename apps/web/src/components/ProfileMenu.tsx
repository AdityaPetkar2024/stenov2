import { useEffect, useRef, useState } from 'react'
import type { HistoryItem, Lang } from '../lib/api'
import { t } from '../lib/i18n'
import type { Session } from '../lib/session'
import { whoActs } from './ChatHistorySidebar'
import LangSelect from './LangSelect'

/** Avatar button + dropdown: who you are, role, language, saved info, voice toggle, logout. */
export default function ProfileMenu({ session, lang, onLang, history, voiceOn, onVoice, onLogout }:
  { session: Session | null; lang: Lang; onLang: (l: Lang) => void; history: HistoryItem[]
    voiceOn: boolean; onVoice: (v: boolean) => void; onLogout: () => void }) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const off = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false) }
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('pointerdown', off); window.addEventListener('keydown', esc)
    return () => { window.removeEventListener('pointerdown', off); window.removeEventListener('keydown', esc) }
  }, [open])
  const name = session?.name || t(lang, 'profile.role_citizen')
  const initial = Array.from((session?.name || '').trim())[0]?.toUpperCase() || '👤'
  const closed = history.filter((h) => whoActs(h.status, h.next_actor) === 'closed').length
  return (
    <div className="relative" ref={box}>
      <button onClick={() => setOpen(!open)} aria-haspopup="menu" aria-expanded={open} aria-label={t(lang, 'profile.title')}
        className="grid h-11 w-11 place-items-center rounded-full bg-stamp text-lg font-extrabold text-white shadow-sm" data-testid="profile-button">
        {initial}
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-13 z-40 mt-2 w-80 max-w-[92vw] rounded-2xl bg-sheet p-4 shadow-2xl ring-1 ring-rule">
          <div className="flex items-center gap-3">
            <div className="grid h-12 w-12 place-items-center rounded-full bg-stamp text-xl font-extrabold text-white">{initial}</div>
            <div className="min-w-0">
              <div className="truncate text-lg font-extrabold">{name}</div>
              <span className="rounded-full bg-paper-deep px-2 py-0.5 text-xs font-bold text-stamp">{t(lang, 'profile.role_citizen')}</span>
            </div>
          </div>
          <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-3 gap-y-2 text-[15px]">
            <dt className="text-ink-soft">{t(lang, 'profile.mobile')}</dt><dd className="font-mono">{session?.phone_masked || '—'}</dd>
            <dt className="text-ink-soft">{t(lang, 'profile.complaints')}</dt>
            <dd>{history.length - closed} {t(lang, 'profile.open')} · {closed} {t(lang, 'profile.closed')}</dd>
          </dl>
          <p className="mt-1 text-xs text-ink-soft">{t(lang, 'profile.saved')}</p>
          <div className="mt-4 text-sm font-semibold text-ink-soft">{t(lang, 'profile.language')}</div>
          <div className="mt-1"><LangSelect value={lang} onChange={onLang} /></div>
          <label className="mt-4 flex min-h-11 cursor-pointer items-center justify-between rounded-xl bg-paper px-3">
            <span className="font-semibold">🔊 {t(lang, 'profile.voice')}</span>
            <input type="checkbox" checked={voiceOn} onChange={(e) => onVoice(e.target.checked)} className="h-5 w-5 accent-[var(--color-stamp)]" />
          </label>
          <button onClick={onLogout} className="mt-4 min-h-11 w-full rounded-xl border-2 border-danger font-bold text-danger">{t(lang, 'ws.logout')}</button>
        </div>
      )}
    </div>
  )
}
