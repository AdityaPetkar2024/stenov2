import type { ReactNode } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { CITIZEN_NAV, useUnread } from '../lib/citizenNav'
import { t } from '../lib/i18n'
import { useLang } from '../lib/lang'
import { clearSession, getSession } from '../lib/session'
import LangSelect from './LangSelect'

/** Same header and navigation on every citizen page (the chat keeps its own sidebar, which links here). */
export default function CitizenShell({ title, children }: { title: string; children: ReactNode }) {
  const [lang, setLang] = useLang()
  const nav = useNavigate()
  const session = getSession('citizen')
  const unread = useUnread()
  return (
    <div className="min-h-full">
      <header className="sticky top-0 z-20 border-b border-rule bg-paper/95 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center gap-3 px-4 py-2.5">
          <a href="/" className="flex flex-col leading-none" aria-label={t(lang, 'ws.home')}>
            <span className="text-[26px] font-extrabold tracking-tight text-stamp">steno</span>
            <span className="mt-0.5 hidden text-xs font-semibold text-ink-soft sm:block">{t(lang, 'tagline')}</span>
          </a>
          <div className="ml-auto flex items-center gap-2">
            <LangSelect value={lang} onChange={setLang} compact />
            <span className="hidden text-sm text-ink-soft md:inline">{session?.name || session?.phone_masked}</span>
            <button onClick={() => { clearSession('citizen'); nav('/login?as=citizen', { replace: true }) }} className="text-sm font-semibold text-danger">{t(lang, 'ws.logout')}</button>
          </div>
        </div>
        <nav className="mx-auto flex max-w-5xl gap-1 overflow-x-auto px-3 pb-2" aria-label={t(lang, 'nav.menu')} data-testid="citizen-nav">
          {CITIZEN_NAV.map(([to, key, icon]) => (
            <NavLink key={to} to={to} end className={({ isActive }) => `flex min-h-11 flex-none items-center gap-1.5 rounded-xl px-3 text-[15px] font-bold ${isActive ? 'bg-stamp text-white' : 'text-ink-soft hover:bg-paper-deep'}`}>
              <span aria-hidden>{icon}</span>{t(lang, key)}
              {to === '/app/notifications' && unread > 0 && <span className="rounded-full bg-ember px-1.5 text-xs text-white" data-testid="unread">{unread}</span>}
            </NavLink>
          ))}
        </nav>
      </header>
      <main className="mx-auto max-w-5xl px-4 pb-16 pt-5">
        <h1 className="text-3xl font-extrabold text-ink">{title}</h1>
        {children}
      </main>
    </div>
  )
}
