import { createClient } from '@supabase/supabase-js'
import { useEffect, useRef } from 'react'

const url = import.meta.env.VITE_SUPABASE_URL as string | undefined
const key = import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined
const sb = url && key ? createClient(url, key) : null
export const realtimeMode = sb ? 'supabase-realtime' : 'polling'

/** Calls `refresh` whenever cases / case_events change (Supabase Realtime), with polling as the fallback. */
export function useLive(refresh: () => void, deps: unknown[] = [], pollMs = 1500) {
  const fn = useRef(refresh)
  fn.current = refresh
  useEffect(() => {
    fn.current()
    const timer = setInterval(() => fn.current(), sb ? pollMs * 6 : pollMs)
    let ch: ReturnType<NonNullable<typeof sb>['channel']> | null = null
    if (sb) {
      ch = sb.channel('steno-live')
        .on('postgres_changes', { event: '*', schema: 'public', table: 'cases' }, () => fn.current())
        .on('postgres_changes', { event: '*', schema: 'public', table: 'case_events' }, () => fn.current())
        .on('postgres_changes', { event: '*', schema: 'public', table: 'case_messages' }, () => fn.current())
        .subscribe()
    }
    return () => { clearInterval(timer); if (ch) sb?.removeChannel(ch) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
}
