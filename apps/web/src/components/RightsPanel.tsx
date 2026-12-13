import { useState } from 'react'
import { api, type Lang } from '../lib/api'
import { t } from '../lib/i18n'
import { browserSTT, listen, speak } from '../lib/voice'
import { lastRag } from './InspectorDrawer'
import { Card, MicIcon } from './ui'

export default function RightsPanel({ lang, caseId, onClose, compact = false }:
  { lang: Lang; caseId?: string | null; onClose?: () => void; compact?: boolean }) {
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const [res, setRes] = useState<any>(null)
  const [rec, setRec] = useState<{ stop: () => void } | null>(null)

  async function ask(text: string) {
    if (!text.trim()) return
    setBusy(true)
    try {
      const r = await api.ask(text, lang, caseId ?? undefined)
      lastRag.trace = r.trace
      setRes(r)
      if (!compact) speak(r.answer_text, (r.language as Lang) ?? lang, r.audio_url)
    } finally { setBusy(false) }
  }
  function mic() {
    if (rec) { rec.stop(); return }
    const l = listen(lang, browserSTT() ? 'browser' : 'server', ({ text }) => { if (text) { setQ(text); ask(text) } }, () => setRec(null))
    setRec(l)
  }
  return (
    <Card className={compact ? '' : 'fixed inset-x-3 bottom-3 top-14 z-30 overflow-y-auto'}>
      <div className="mb-3 flex items-center gap-2">
        <h2 className="text-xl font-extrabold">{compact ? 'Law & Policy Lookup' : t(lang, 'ask_rights')}</h2>
        {onClose && <button className="ml-auto rounded-full bg-ink/10 px-3 py-1" onClick={onClose}>✕</button>}
      </div>
      <div className="flex gap-2">
        {!compact && <button onClick={mic} className={`big-btn flex h-14 w-14 items-center justify-center bg-ember text-white ${rec ? 'listening' : ''}`}><MicIcon size={28} /></button>}
        <input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && ask(q)}
          placeholder={compact ? 'e.g. disconnection notice period' : t(lang, 'type_instead')} className="flex-1 rounded-2xl border border-ink/20 px-3" />
        <button disabled={busy} onClick={() => ask(q)} className="rounded-2xl bg-ink px-4 font-bold text-white">{busy ? '…' : '→'}</button>
      </div>
      {res && (
        <div className="mt-4 space-y-3">
          <p className={`text-lg ${res.can_answer ? '' : 'text-ember font-semibold'}`}>{res.answer_text}</p>
          {!res.can_answer && <p className="text-xs text-ink/60">Not answered: {res.refusal_reason} (Steno abstains when the official text it has does not state the answer)</p>}
          {res.claims?.length > 0 && <h3 className="text-sm font-bold uppercase tracking-wide text-ink/60">{t(lang, 'sources')}</h3>}
          {res.claims?.map((c: any, i: number) => (
            <div key={i} className="rounded-2xl bg-paper p-3 text-sm">
              <div className="font-bold">{c.section_ref} · {c.doc_title}</div>
              <blockquote className="my-1 border-l-4 border-leaf pl-2 italic">“{c.verbatim_quote}”</blockquote>
              <div className="text-xs text-ink/60">✓ verbatim match · verified {c.verified_at} · <a className="underline" href={c.source_url} target="_blank">official source</a></div>
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}
