import { useEffect, useState } from 'react'
import { api } from './api'

export const CITIZEN_NAV: [string, string, string][] = [
  ['/app', 'nav.ask', '💬'], ['/app/grievances', 'nav.grievances', '🗂'], ['/app/documents', 'nav.documents', '📄'],
  ['/app/directory', 'nav.directory', '🏢'], ['/app/notifications', 'nav.notifications', '🔔'], ['/app/help', 'nav.help', '❓'],
]
const SEEN_KEY = 'steno.notices_seen'

/** Unread updates from the department since the citizen last opened Notifications. */
export function useUnread() {
  const [n, setN] = useState(0)
  useEffect(() => {
    const seen = localStorage.getItem(SEEN_KEY) || ''
    api.myNotifications().then((list) => setN(list.filter((x) => x.at > seen).length)).catch(() => {})
  }, [])
  return n
}
export const markNoticesSeen = () => localStorage.setItem(SEEN_KEY, new Date().toISOString())
