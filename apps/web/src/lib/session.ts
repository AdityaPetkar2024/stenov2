export type Role = 'citizen' | 'officer'
export type Session = { token: string; role: Role; name?: string; phone_masked?: string; department?: string; department_label?: string }

// one role at a time: signing in as a citizen signs the officer out, and the other way round
const key = (r: Role) => `steno.session.${r}`

function read(r: Role): Session | null {
  try {
    const s = JSON.parse(localStorage.getItem(key(r)) || 'null') as Session | null
    if (!s?.token) return null
    const exp = JSON.parse(atob(s.token.split('.')[0].replace(/-/g, '+').replace(/_/g, '/'))).exp
    if (exp && exp * 1000 < Date.now()) { localStorage.removeItem(key(r)); return null }
    return s
  } catch { return null }
}

export function getSession(role?: Role): Session | null {
  if (role) return read(role)
  return read('citizen') ?? read('officer')
}
export const setSession = (s: Session) => {
  const other: Role = s.role === 'citizen' ? 'officer' : 'citizen'
  localStorage.removeItem(key(other))
  if (other === 'citizen') localStorage.removeItem('steno.chat')
  localStorage.setItem(key(s.role), JSON.stringify(s))
}
/** Who is signed in on this browser (citizen first if an older version left both). */
export const activeRole = (): Role | null => (read('citizen') ? 'citizen' : read('officer') ? 'officer' : null)
export const clearSession = (role: Role = 'citizen') => {
  localStorage.removeItem(key(role))
  if (role === 'citizen') localStorage.removeItem('steno.chat')
}
/** Officer token for officer-desk calls; the citizen token everywhere else. */
export const authHeader = (path = ''): Record<string, string> => {
  const s = path.startsWith('/admin') ? read('officer') : (window.location.pathname.startsWith('/admin') ? read('officer') ?? read('citizen') : read('citizen') ?? read('officer'))
  return s ? { Authorization: `Bearer ${s.token}` } : {}
}
