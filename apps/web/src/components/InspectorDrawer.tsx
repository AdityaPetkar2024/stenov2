import { useEffect, useState } from 'react'
import { api } from '../lib/api'

export const lastRag: { trace?: any } = {}

export default function InspectorDrawer({ caseId }: { caseId?: string | null }) {
  const [open, setOpen] = useState(false)
  const [traces, setTraces] = useState<any[]>([])
  const [tab, setTab] = useState<'traces' | 'rag' | 'card'>('traces')
  const [card, setCard] = useState<any>(null)
  useEffect(() => {
    if (!open) return
    const load = () => { if (caseId) api.traces(caseId).then(setTraces).catch(() => {}) }
    load()
    fetch((import.meta.env.VITE_API_URL ?? '/api') + '/procedures/elec_billing_bescom_ka').then((r) => r.json()).then(setCard)
    const t = setInterval(load, 2500)
    return () => clearInterval(t)
  }, [open, caseId])
  const rag = lastRag.trace
  return (
    <>
      <button onClick={() => setOpen(!open)} title="Judge inspector"
        className="fixed right-2 top-[70px] z-50 h-8 w-8 rounded-full bg-ink text-white text-xs font-bold opacity-60 hover:opacity-100">{'{ }'}</button>
      {open && (
        <div className="fixed inset-y-0 right-0 z-40 w-full max-w-xl overflow-y-auto bg-ink p-4 font-mono text-xs text-white/90 shadow-2xl">
          <div className="mb-3 flex items-center gap-2">
            <b className="text-sm">Inspector</b>
            {(['traces', 'rag', 'card'] as const).map((k) => (
              <button key={k} onClick={() => setTab(k)} className={`rounded px-2 py-1 ${tab === k ? 'bg-white text-ink' : 'bg-white/10'}`}>{k}</button>
            ))}
            <button className="ml-auto rounded bg-white/10 px-2 py-1" onClick={() => setOpen(false)}>close</button>
          </div>
          {tab === 'traces' && (caseId ? traces.map((t, i) => (
            <details key={i} className="mb-2 rounded bg-white/5 p-2" open={i === traces.length - 1}>
              <summary><b>{t.tool_name}</b> <span className="text-white/50">{t.latency_ms}ms</span></summary>
              <pre className="whitespace-pre-wrap">in: {JSON.stringify(t.input_json, null, 1)}</pre>
              <pre className="whitespace-pre-wrap text-sun">out: {JSON.stringify(t.output_json, null, 1)}</pre>
            </details>
          )) : <p>No case selected.</p>)}
          {tab === 'rag' && (rag ? (
            <div>
              <p>Original: {rag.original_query}</p>
              <p>Rewritten: {rag.rewritten_query}</p>
              {rag.stages.map((s: any, i: number) => (
                <details key={i} className="mb-2 rounded bg-white/5 p-2" open>
                  <summary><b>{s.stage}</b> <span className="text-white/50">@{s.ms}ms</span></summary>
                  <pre className="whitespace-pre-wrap">{JSON.stringify(s, null, 1)}</pre>
                </details>
              ))}
            </div>
          ) : <p>Ask a rights question to see the RAG trace.</p>)}
          {tab === 'card' && <pre className="whitespace-pre-wrap">{JSON.stringify(card, null, 1)}</pre>}
        </div>
      )}
    </>
  )
}
