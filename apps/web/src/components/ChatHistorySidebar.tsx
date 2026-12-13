import { Link } from 'react-router-dom'
import type { HistoryItem, Lang } from '../lib/api'
import { t } from '../lib/i18n'
import { CITIZEN_NAV, useUnread } from '../lib/citizenNav'

export function whoActs(status: string, nextActor: string): 'citizen' | 'officer' | 'closed' {
  if (['closed', 'rejected'].includes(status)) return 'closed'
  if (['resolved', 'awaiting_info'].includes(status)) return 'citizen'   // accept / dispute, or answer the officer
  if (['submitted', 'reopened', 'escalated', 'under_review', 'in_progress'].includes(status)) return 'officer'
  return nextActor === 'officer' ? 'officer' : 'citizen'
}

export function WhoBadge({ status, nextActor, lang, big = false }: { status: string; nextActor: string; lang: Lang; big?: boolean }) {
  const w = whoActs(status, nextActor)
  const cls = w === 'citizen' ? 'bg-marigold text-ink' : w === 'officer' ? 'bg-stamp text-white' : 'bg-leaf text-white'
  const label = w === 'citizen' ? `👉 ${t(lang, 'ws.your_turn')}` : w === 'officer' ? `⏳ ${t(lang, 'ws.waiting_officer')}` : `✓ ${t(lang, 'ws.closed')}`
  return <span className={`inline-flex items-center rounded-full font-bold ${big ? 'px-4 py-1.5 text-base' : 'px-2 py-0.5 text-xs'} ${cls}`}>{label}</span>
}

function day(iso: string, lang: Lang) {
  const d = new Date(iso)
  const now = new Date()
  const diff = Math.floor((now.setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 86400000)
  if (diff <= 0) return { en: 'Today', kn: 'ಇಂದು', hi: 'आज' }[lang]
  if (diff === 1) return { en: 'Yesterday', kn: 'ನಿನ್ನೆ', hi: 'कल' }[lang]
  if (diff < 7) return { en: 'This week', kn: 'ಈ ವಾರ', hi: 'इस हफ़्ते' }[lang]
  return { en: 'Older', kn: 'ಹಳೆಯವು', hi: 'पुरानी' }[lang]
}

/** Claude / ChatGPT / Gemini-style history: New chat on top, then conversations grouped by day. */
export default function ChatHistorySidebar({ lang, items, activeId, open, collapsed = false, loading = false, onClose, onCollapse, onSelect, onNew, onLogout, who }:
  { lang: Lang; items: HistoryItem[]; activeId?: string; open: boolean; collapsed?: boolean; loading?: boolean; onClose: () => void
    onCollapse?: () => void; onSelect: (id: string) => void; onNew: () => void; onLogout: () => void; who?: string }) {
  const unread = useUnread()
  const groups: [string, HistoryItem[]][] = []
  for (const it of items) {
    const g = day(it.updated_at, lang)
    const last = groups[groups.length - 1]
    if (last && last[0] === g) last[1].push(it); else groups.push([g, [it]])
  }
  return (
    <>
      {open && <div className="fixed inset-0 z-30 bg-ink/30 md:hidden" onClick={onClose} />}
      <aside className={`fixed inset-y-0 left-0 z-40 flex w-80 max-w-[85vw] flex-col border-r border-rule bg-paper-deep transition-transform ${collapsed ? 'md:-translate-x-full' : 'md:translate-x-0'} ${open ? 'translate-x-0' : '-translate-x-full'}`}
        aria-label={t(lang, 'ws.history')} data-collapsed={collapsed}>
        <div className="flex items-center justify-between px-4 pt-4">
          <a href="/" className="flex flex-col leading-none" aria-label={t(lang, 'ws.home')}>
            <span className="text-[28px] font-extrabold tracking-tight text-stamp">steno</span>
            <span className="mt-0.5 text-xs font-semibold text-ink-soft">{t(lang, 'tagline')}</span>
          </a>
          <button className="rounded-full px-3 py-1 text-ink-soft md:hidden" onClick={onClose} aria-label="Close">✕</button>
          {onCollapse && <button className="hidden h-10 w-10 place-items-center rounded-xl text-ink-soft hover:bg-sheet md:grid" onClick={onCollapse}
            aria-label={t(lang, 'ws.hide_sidebar')} title={t(lang, 'ws.hide_sidebar')}>
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="3" /><path d="M9 4v16M15 10l-2 2 2 2" /></svg>
          </button>}
        </div>
        <button onClick={onNew} className="mx-4 mt-4 flex min-h-14 items-center justify-center gap-2 rounded-2xl bg-stamp text-lg font-bold text-white shadow-sm">
          ＋ {t(lang, 'ws.new_chat')}
        </button>
        <nav className="mx-3 mt-3 grid grid-cols-2 gap-1" aria-label={t(lang, 'ws.menu_links')} data-testid="sidebar-links">
          {CITIZEN_NAV.slice(1).map(([to, key, icon]) => (
            <Link key={to} to={to} className="flex min-h-11 items-center gap-1.5 rounded-xl px-2 text-[15px] font-semibold text-ink hover:bg-sheet">
              <span aria-hidden>{icon}</span><span className="truncate">{t(lang, key)}</span>
              {to === '/app/notifications' && unread > 0 && <span className="ml-auto rounded-full bg-ember px-1.5 text-xs text-white">{unread}</span>}
            </Link>
          ))}
        </nav>
        <h2 className="mt-4 px-4 text-sm font-semibold text-ink-soft">{t(lang, 'ws.history')}</h2>
        <nav className="mt-1 flex-1 overflow-y-auto px-2 pb-4">
          {loading && items.length === 0 && [0, 1, 2, 3].map((i) => <div key={i} className="skeleton mx-1 mt-3 h-14" />)}
          {!loading && items.length === 0 && (
            <div className="mx-1 mt-3 rounded-2xl border-2 border-dashed border-rule p-4 text-center">
              <div className="text-3xl" aria-hidden>🗂</div>
              <div className="mt-1 font-bold">{t(lang, 'ws.empty_title')}</div>
              <p className="mt-1 text-sm text-ink-soft">{t(lang, 'ws.empty_body')}</p>
            </div>
          )}
          {groups.map(([g, list]) => (
            <div key={g} className="mt-2">
              <div className="px-2 py-1 text-xs font-semibold uppercase tracking-wide text-ink-soft/80">{g}</div>
              {list.map((it) => (
                <button key={it.id} onClick={() => onSelect(it.id)}
                  className={`block w-full rounded-xl px-3 py-2.5 text-left ${it.id === activeId ? 'bg-sheet shadow-sm' : 'hover:bg-sheet/60'}`}>
                  <div className="truncate text-[16px] font-semibold">{it.title || t(lang, 'ws.new_chat')}</div>
                  <div className="mt-1 flex items-center gap-2">
                    <WhoBadge status={it.status} nextActor={it.next_actor} lang={lang} />
                    {it.docket_number && <span className="truncate font-mono text-[11px] text-ink-soft">{it.docket_number}</span>}
                  </div>
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className="flex items-center justify-between border-t border-rule px-4 py-3 text-sm text-ink-soft">
          <span className="truncate">{who}</span>
          <button onClick={onLogout} className="font-semibold text-danger">{t(lang, 'ws.logout')}</button>
        </div>
      </aside>
    </>
  )
}
