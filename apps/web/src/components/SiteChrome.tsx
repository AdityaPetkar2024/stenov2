import { Link, useNavigate } from 'react-router-dom'
import { useLang } from '../lib/lang'
import { t } from '../lib/i18n'
import { activeRole } from '../lib/session'
import LangSelect from './LangSelect'

/** Public header: brand, section links, language, Citizen / Officer login (or "My complaints" once signed in). */
export function SiteHeader() {
  const [lang, setLang] = useLang()
  const nav = useNavigate()
  const role = activeRole()
  const citizen = role === 'citizen'
  const officer = role === 'officer'
  return (
    <header className="sticky top-0 z-30 border-b border-rule bg-paper/90 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-2.5">
        <Link to="/" className="flex flex-col leading-none" aria-label="Steno home">
          <span className="text-[28px] font-extrabold tracking-tight text-stamp">steno</span>
          <span className="mt-0.5 hidden text-xs font-semibold text-ink-soft sm:block" data-testid="tagline">{t(lang, 'tagline')}</span>
        </Link>
        <nav className="ml-4 hidden items-center gap-1 lg:flex" aria-label="Sections">
          <a href="/#how" className="rounded-lg px-3 py-2 font-semibold text-ink-soft hover:text-stamp">{t(lang, 'home.nav_how')}</a>
          <a href="/#departments" className="rounded-lg px-3 py-2 font-semibold text-ink-soft hover:text-stamp">{t(lang, 'home.nav_departments')}</a>
          <a href="/#rights" className="rounded-lg px-3 py-2 font-semibold text-ink-soft hover:text-stamp">{t(lang, 'home.nav_rights')}</a>
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <LangSelect value={lang} onChange={setLang} compact />
          {!officer && (citizen
            ? <button onClick={() => nav('/app')} className="hidden min-h-11 rounded-xl bg-stamp px-4 font-bold text-white sm:block">{t(lang, 'home.my_complaints')}</button>
            : <button onClick={() => nav('/login?as=citizen')} className="hidden min-h-11 rounded-xl bg-stamp px-4 font-bold text-white sm:block" data-testid="nav-citizen-login">{t(lang, 'home.citizen_login')}</button>)}
          {!citizen && (
            <button onClick={() => (officer ? window.location.assign('/admin') : nav('/login?as=officer'))} data-testid="nav-officer"
              className="hidden min-h-11 rounded-xl border-2 border-stamp px-4 font-bold text-stamp md:block">
              {officer ? t(lang, 'home.officer_desk') : t(lang, 'home.officer_login')}
            </button>)}
        </div>
      </div>
    </header>
  )
}

export function SiteFooter() {
  const [lang] = useLang()
  const role = activeRole()
  return (
    <footer className="mt-16 border-t border-rule bg-paper-deep">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:grid-cols-3">
        <div>
          <div className="text-[28px] font-extrabold leading-none tracking-tight text-stamp">steno</div>
          <p className="mt-2 text-ink-soft">{t(lang, 'home.footer_tag')}</p>
        </div>
        <div>
          <h3 className="font-bold text-ink">{t(lang, 'home.footer_help')}</h3>
          <ul className="mt-2 space-y-1 text-ink-soft">
            <li>BESCOM · <a className="font-mono underline" href="tel:1912">1912</a></li>
            <li>{t(lang, 'home.footer_pds')} · <a className="font-mono underline" href="tel:1967">1967</a></li>
          </ul>
        </div>
        <div>
          <h3 className="font-bold text-ink">{t(lang, 'home.footer_links')}</h3>
          <ul className="mt-2 space-y-1 text-ink-soft">
            {role !== 'officer' && <li><Link className="underline" to={role === 'citizen' ? '/app' : '/login?as=citizen'}>{t(lang, role === 'citizen' ? 'home.my_complaints' : 'home.citizen_login')}</Link></li>}
            {role !== 'citizen' && <li><Link className="underline" to={role === 'officer' ? '/admin' : '/login?as=officer'}>{t(lang, role === 'officer' ? 'home.officer_desk' : 'home.officer_login')}</Link></li>}
            <li><a className="underline" href="/#rights">{t(lang, 'home.nav_rights')}</a></li>
          </ul>
        </div>
      </div>
      <p className="border-t border-rule px-4 py-4 text-center text-sm text-ink-soft">{t(lang, 'home.footer_note')}</p>
    </footer>
  )
}
