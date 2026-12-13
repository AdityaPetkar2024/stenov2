import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import InspectorDrawer from '../components/InspectorDrawer'
import LetterSheet from '../components/LetterSheet'
import RightsPanel from '../components/RightsPanel'
import { Card, MicIcon, Pill } from '../components/ui'
import { API, api, fieldsOf, type AdminCase, type AdminFacets, type AdminFilter, type DocMeta } from '../lib/api'
import { useLive } from '../lib/live'
import { clearSession, getSession } from '../lib/session'
import { useVoiceMode } from '../lib/useVoiceMode'
import { listen, markServerSttDown, speak, stopSpeaking, type Listener } from '../lib/voice'

/* The officer desk, simplified (v21.3): three buckets, one case, one "next step" card.
   Everything else (conversation, history, escalation route, demo tools, rights lookup) is one click away under "More". */

const STATUS_TONE: Record<string, 'ink' | 'leaf' | 'ember' | 'sun'> = {
  submitted: 'sun', reopened: 'ember', escalated: 'ember', under_review: 'sun', in_progress: 'sun', awaiting_info: 'ink',
  resolved: 'leaf', closed: 'leaf', rejected: 'ink', draft: 'ink', awaiting_consent: 'ink', ready_to_submit: 'ink',
}
const STATUS_LABEL: Record<string, string> = {
  submitted: 'New', reopened: 'Reopened by citizen', escalated: 'Escalated', under_review: 'Under review', in_progress: 'In progress',
  awaiting_info: 'Waiting for citizen', resolved: 'Resolved, citizen to confirm', closed: 'Closed', rejected: 'Rejected',
  draft: 'Citizen drafting', awaiting_consent: 'Citizen drafting', ready_to_submit: 'Citizen drafting',
}
const CHECK_LABEL: Record<string, string> = {
  has_supporting_proof: 'Proof recorded (amount, reference or date)',
  not_mechanical_boilerplate: 'A specific note, not "checked and closed"',
  addresses_discrepancy: 'Every flagged problem is answered',
}
const BUCKETS: [string, string, 'todo' | 'waiting' | 'done' | 'total'][] = [
  ['todo', 'To do', 'todo'], ['waiting', 'Waiting', 'waiting'], ['done', 'Done', 'done'], ['filed', 'All', 'total'],
]
const TYPE_LABEL: Record<string, string> = {
  elec_billing_bescom_ka: 'Wrong / high bill', elec_no_supply_bescom_ka: 'No power supply',
  elec_disconnection_bescom_ka: 'Disconnected', elec_meter_fault_bescom_ka: 'Faulty meter',
  elec_new_connection_bescom_ka: 'New connection delayed', ration_pds_ka: 'Ration / PDS grievance',
  ekhata_gba_ka: 'Property e-Khata / mutation grievance',
}
const DEPT_BADGE: Record<string, { label: string; cls: string }> = {
  electricity: { label: '⚡ BESCOM', cls: 'bg-amber-500/15 text-amber-800' },
  ration: { label: '🌾 Ration · PDS', cls: 'bg-emerald-600/15 text-emerald-800' },
  khata: { label: '🏠 e-Khata · GBA', cls: 'bg-blue-600/15 text-blue-800' },
}
const FIELD_LABEL: Record<string, string> = {
  account_id: 'Account no.', consumer_name: 'Consumer name', taluk: 'Taluk / area', disputed_amount: 'Bill amount (₹)',
  previous_avg_amount: 'Usual bill (₹)', bill_date: 'Bill date', due_date: 'Due date', bill_paid: 'Bill paid?',
  disconnection_date: 'Disconnected on', notice_received: 'Notice received?', outage_since: 'No power since',
  complaint_date: 'Complained on', meter_problem: 'Meter problem', application_number: 'Application no.',
  application_date: 'Applied on', area_type: 'Area type', ration_card_number: 'Ration card no.',
  ration_card_type: 'Card type', family_members: 'Family members', ration_month: 'Month', ration_problem: 'Problem',
  ration_received_kg: 'Received (kg)', epid: 'Property ePID / Application no.', khata_problem: 'e-Khata issue',
  khata_applied_date: 'e-Khata applied on',
}
const FLAG_LABEL: Record<string, string> = {
  high_bill_discrepancy: 'Bill much higher than usual', due_date_violation_15d: 'Less than 15 days given to pay',
  arrears_beyond_2y: 'Arrears older than 2 years', disconnected_despite_payment: 'Disconnected though the bill was paid',
  disconnection_disputed: 'Disconnection disputed', disconnection_without_notice: 'Disconnected without notice',
  meter_fault_reported: 'Meter fault reported', meter_test_overdue_30d: 'Meter test overdue (30 days)',
  new_connection_delay: 'New connection later than the time limit', new_connection_pending: 'New connection pending',
  ration_biometric_denial: 'Ration refused: fingerprint failed', ration_card_modification_issue: 'Ration card modification / cancellation issue',
  ration_grievance: 'Ration problem reported', ration_not_given: 'Ration not given',
  ration_short_supply: 'Less ration than entitled', supply_interruption: 'Power supply interrupted',
  khata_sakala_delay_30d: 'e-Khata delayed past 30-day Sakala limit (₹20/day penalty)',
  khata_mutation_rejected: 'Khata transfer / mutation rejected or stalled',
  khata_record_mismatch: 'Draft e-Khata owner name / area mismatch',
  khata_b_to_a_pending: 'B-to-A Khata conversion / New Khata pending',
  khata_final_pending: 'Final e-Khata issuance pending',
}
const LANG_NAME: Record<string, string> = { en: 'English', hi: 'Hindi', kn: 'Kannada' }
const label = (k: string, map: Record<string, string>) => map[k] ?? k.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())

type AdminMsg = { role: string; text: string; created_at?: string }
type FormField = { key: string; label: string; kind: 'text' | 'choice' | 'ref' | 'amount' | 'datetime'; required: boolean
  min_len: number; options: string[]; when: [string, string] | null; hint: string; must?: string | null }
type Hist = { at: string; from: string | null; to: string; by: string; note: string }
type Step = 'resolve' | 'request_info' | 'reject'

function SlaBadge({ c }: { c: { sla_days_left?: number | null; overdue?: boolean; status: string; demo_days?: number } }) {
  if (c.sla_days_left == null) return null
  const d = c.sla_days_left
  const tone = c.overdue ? 'bg-ember text-white' : d <= 3 ? 'bg-marigold text-ink' : 'bg-leaf/15 text-leaf'
  const text = c.status === 'escalated' ? 'Escalated' : c.overdue ? `Overdue ${Math.ceil(-d)}d` : `${Math.floor(d)}d left`
  return (
    <span data-testid="sla" title={c.demo_days ? `Includes ${c.demo_days} simulated demo days` : 'Days left to act, counted from filing'}
      className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${tone}`}>⏱ {text}{c.demo_days ? ' · demo time' : ''}</span>
  )
}

function ago(iso: string) { const s = (Date.now() - new Date(iso).getTime()) / 1000; return s < 60 ? `${Math.round(s)}s` : s < 3600 ? `${Math.round(s / 60)}m` : s < 86400 ? `${Math.round(s / 3600)}h` : `${Math.round(s / 86400)}d` }
const shown = (f: FormField, v: Record<string, string>) => !f.when || (v[f.when[0]] ?? '').toLowerCase() === f.when[1]

async function downloadDoc(id: string) {
  const f = await api.documentPdf(id)
  const url = URL.createObjectURL(f)
  const a = document.createElement('a'); a.href = url; a.download = f.name; document.body.appendChild(a); a.click(); a.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 4000)
}

/** Officers can dictate a note instead of typing it (English; Sarvam if configured, else the browser's recogniser). */
function Dictate({ onText, label = 'Dictate', big = false }: { onText: (t: string) => void; label?: string; big?: boolean }) {
  const mode = useVoiceMode()
  const [on, setOn] = useState(false)
  const [err, setErr] = useState('')
  const ref = useRef<Listener | null>(null)
  useEffect(() => () => ref.current?.cancel(), [])
  function toggle() {
    if (on) { ref.current?.stop(); return }
    setErr(''); setOn(true)
    ref.current = listen('en', mode, async (r) => {
      if (r.text) { onText(r.text); return }
      if (r.blob) {
        try { const t = (await api.listenLogin(r.blob, 'en')).transcript; if (t) onText(t); else setErr('Did not catch that, try again.') }
        catch { markServerSttDown(); setErr('Speech service unavailable; tap the mic again to use the browser, or type.') }
      }
    }, () => setOn(false), (k) => setErr(k === 'denied' ? 'Microphone permission denied.' : 'Could not record.'))
  }
  return (
    <span className="inline-flex items-center gap-2">
      <button type="button" onClick={toggle} data-testid={big ? 'speak-update' : 'dictate'} aria-pressed={on} title={label}
        className={big
          ? `inline-flex min-h-14 items-center gap-2 rounded-2xl px-5 text-base font-extrabold ${on ? 'bg-marigold text-ink' : 'bg-stamp text-white'}`
          : `inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-bold ${on ? 'bg-marigold text-ink' : 'bg-paper-deep text-stamp'}`}>
        <MicIcon size={big ? 22 : 14} /> {on ? 'Listening… tap to stop' : label}
      </button>
      {err && <span className="text-xs text-danger">{err}</span>}
    </span>
  )
}

function More({ title, children, testid }: { title: string; children: ReactNode; testid?: string }) {
  return (
    <details className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-ink/5" data-testid={testid}>
      <summary className="cursor-pointer text-sm font-bold text-ink">{title}</summary>
      <div className="mt-3">{children}</div>
    </details>
  )
}

export default function OfficerDashboard() {
  const nav = useNavigate()
  const me = getSession('officer')
  const [queue, setQueue] = useState<AdminCase[]>([])
  const [facets, setFacets] = useState<AdminFacets | null>(null)
  const [filter, setFilter] = useState<AdminFilter>({ scope: 'todo', sort: 'sla' })
  const [qText, setQText] = useState('')
  const [letterOpen, setLetterOpen] = useState(false)
  const [sel, setSel] = useState<string | null>(null)
  const [detail, setDetail] = useState<any>(null)
  const [step, setStep] = useState<Step>('resolve')
  const [note, setNote] = useState('')
  const [form, setForm] = useState<Record<string, string>>({})
  const [touched, setTouched] = useState(false)
  const [spoken, setSpoken] = useState('')
  const [fillMsg, setFillMsg] = useState('')
  const [filling, setFilling] = useState(false)
  async function voiceFill(text: string) {
    if (!sel || !text.trim()) return
    setFilling(true); setFillMsg('')
    try {
      const r = await api.voiceFill(sel, text)
      setForm((f) => ({ ...f, ...r.values }))
      if (r.note) setNote(r.note)
      setTouched(true)
      setFillMsg(r.missing.length ? `Filled ${r.filled.length} fields. Still needed: ${r.missing.join(', ')}. Say it, or fill it in.`
        : `Filled all ${r.filled.length} fields from your voice. Check them, then send.`)
    } catch (e) { setFillMsg((e as Error).message) } finally { setFilling(false) }
  }
  const [actErr, setActErr] = useState('')
  const [preview, setPreview] = useState<any>(null)
  const [result, setResult] = useState<any>(null)
  const [busy, setBusy] = useState(false)

  // polls overlap: a slow answer for an older filter (before a search or a bucket change) must not replace the list
  const current = useRef('')
  current.current = JSON.stringify(filter)
  useLive(() => {
    const key = JSON.stringify(filter)
    api.adminCases(filter).then((q) => { if (key !== current.current) return; setQueue(q); if (!sel && q[0]) setSel(q[0].id) }).catch(() => {})
    api.adminFacets().then(setFacets).catch(() => {})
    if (sel) api.adminCase(sel).then(setDetail).catch(() => {})
  }, [sel, filter.scope, filter.department, filter.q, filter.sort])

  useEffect(() => { const h = setTimeout(() => setFilter((f) => ({ ...f, q: qText.trim() || undefined })), 250); return () => clearTimeout(h) }, [qText])
  useEffect(() => { setSel(null); setDetail(null) }, [filter.scope, filter.department])
  useEffect(() => { setResult(null); setPreview(null); setNote(''); setForm({}); setTouched(false); setSpoken(''); setFillMsg(''); setActErr(''); setStep('resolve'); stopSpeaking() }, [sel])

  const actions: string[] = detail?.allowed_actions ?? []
  const canResolve = actions.includes('resolve')
  const fields: FormField[] = detail?.resolution_form ?? []

  useEffect(() => {
    if (!sel || !detail || !canResolve || step !== 'resolve') return
    const h = setTimeout(() => {
      api.resolve(sel, { resolution_note: note, form, dry_run: true } as any).then((r) => setPreview(r.decision)).catch(() => {})
    }, 300)
    return () => clearTimeout(h)
  }, [note, form, sel, canResolve, step]) // eslint-disable-line react-hooks/exhaustive-deps

  const refresh = () => {
    api.adminFacets().then(setFacets)
    const key = JSON.stringify(filter)
    api.adminCases(filter).then((q) => { if (key === current.current) setQueue(q) })
  }

  async function submit() {
    if (!sel) return
    setBusy(true); setTouched(true)
    try {
      const r = await api.resolve(sel, { resolution_note: note, form } as any)
      setResult(r.decision)
      if (r.decision.allowed) { setDetail(await api.adminCase(sel)); refresh() }
    } finally { setBusy(false) }
  }

  async function act(action: string, withNote = '') {
    if (!sel) return
    setBusy(true); setActErr('')
    try { setDetail(await api.adminAction(sel, action, withNote)); setNote(''); refresh() }
    catch (e) { setActErr((e as Error).message) } finally { setBusy(false) }
  }

  async function exportCsv() {
    const blob = await api.adminCsv(filter)
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob)
    a.download = `steno-cases-${new Date().toISOString().slice(0, 10)}.csv`; a.click(); URL.revokeObjectURL(a.href)
  }

  const f = fieldsOf(detail)
  const flags: any[] = detail?.audit_result?.flags ?? []
  const decision = result ?? preview
  const fieldErr: Record<string, string> = (touched || result) ? (decision?.field_errors ?? {}) : {}
  const bill = detail?.events?.find((e: any) => e.event_type === 'bill_uploaded')
  const deptLabel = me?.department_label || (me?.department && me.department !== 'all' ? me.department : 'All departments')
  const k = facets?.kpis
  const amount = f.disputed_amount?.field_value
  const typeName = detail ? (TYPE_LABEL[detail.card_id] ?? 'Complaint') : ''
  const quick = actions.filter((a) => a === 'review' || a === 'take')
  const steps: [Step, string][] = [['resolve', 'Resolve'], ['request_info', 'Ask the citizen'], ['reject', 'Reject']]
  const available = steps.filter(([s]) => (s === 'resolve' ? canResolve : actions.includes(s)))

  function readAloud() {
    if (!detail) return
    const parts = [`${typeName}${amount ? `, rupees ${amount}` : ''}.`, detail.citizen_name ? `Citizen ${detail.citizen_name}.` : '',
      detail.location ? `Location ${detail.location}.` : '', ...flags.map((fl) => `${label(fl.code, FLAG_LABEL)}. ${fl.detail}`),
      f.issue_summary_en ? `In the citizen's words: ${f.issue_summary_en.field_value}` : '']
    speak(parts.filter(Boolean).join(' '), 'en')
  }

  return (
    <div className="flex h-full bg-paper text-ink">
      <aside className="flex w-80 shrink-0 flex-col border-r border-rule bg-sheet">
        <div className="border-b border-rule p-4">
          <div className="flex items-center gap-2">
            <span className="text-[24px] font-extrabold leading-none tracking-tight text-stamp">steno</span>
            <span className="rounded-full bg-stamp px-2 py-0.5 text-xs font-bold text-white">Officer</span>
            <button onClick={() => { clearSession('officer'); nav('/login?as=officer', { replace: true }) }} className="ml-auto text-sm font-semibold text-danger">Log out</button>
          </div>
          <p className="mt-2 text-sm font-bold" data-testid="officer-dept">{deptLabel}</p>
          <p className="text-xs text-ink-soft">{me?.name}</p>
        </div>
        <nav className="grid grid-cols-2 gap-1 border-b border-rule p-2" aria-label="Sections" data-testid="admin-sections">
          {BUCKETS.map(([key, text, kk]) => (
            <button key={key} onClick={() => setFilter({ ...filter, scope: key, sort: key === 'todo' ? 'sla' : 'recent' })} aria-pressed={filter.scope === key}
              data-testid={`section-${key}`}
              className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm font-semibold ${filter.scope === key ? 'bg-stamp text-white' : 'text-ink hover:bg-paper'}`}>
              <span>{text}</span>
              {k && <span className={`rounded-full px-2 text-xs ${filter.scope === key ? 'bg-white/20' : 'bg-paper-deep'}`}>{k[kk] ?? 0}</span>}
            </button>
          ))}
        </nav>
        {k && k.overdue > 0 && (
          <button onClick={() => setFilter({ ...filter, scope: 'overdue', sort: 'sla' })} data-testid="section-overdue"
            className="mx-2 mt-2 rounded-lg bg-ember/10 px-3 py-2 text-left text-sm font-bold text-ember">⚠ {k.overdue} overdue · show</button>
        )}
        <div className="p-2">
          <input value={qText} onChange={(e) => setQText(e.target.value)} placeholder="Search name, docket, account, area"
            aria-label="Search cases" data-testid="admin-search" className="w-full rounded-lg border border-rule bg-paper px-3 py-2 text-sm" />
          {(!me?.department || me.department === 'all') && (
            <select value={filter.department ?? ''} onChange={(e) => setFilter({ ...filter, department: e.target.value || undefined })} aria-label="Department"
              className="mt-2 w-full rounded-lg border border-rule bg-paper px-2 py-1.5 text-sm">
              <option value="">All departments</option>
              <option value="electricity">⚡ Electricity · BESCOM</option>
              <option value="ration">🌾 Food & Civil Supplies · Ration</option>
              <option value="khata">🏠 Property e-Khata · GBA / BBMP</option>
            </select>
          )}
        </div>
        <div className="flex-1 overflow-y-auto">
          {queue.length === 0 && <p className="p-4 text-sm text-ink/50">{filter.q ? 'No cases match.' : filter.scope === 'todo' ? 'Nothing to do right now.' : 'Nothing here.'}</p>}
          {queue.map((q) => {
            const qf = fieldsOf(q)
            return (
              <button key={q.id} onClick={() => setSel(q.id)} data-testid="admin-case"
                className={`block w-full border-b border-ink/5 px-4 py-3 text-left ${sel === q.id ? 'bg-marigold/25' : 'hover:bg-paper'}`}>
                <div className="flex items-center gap-2">
                  <span className="font-semibold">{TYPE_LABEL[q.card_id] ?? 'Complaint'}{qf.disputed_amount ? ` · ₹${qf.disputed_amount.field_value}` : ''}</span>
                  <span className="ml-auto text-xs text-ink/50">{ago(q.updated_at)}</span>
                </div>
                <div className="mt-0.5 truncate text-xs text-ink-soft">{q.citizen_name ?? 'Citizen'}{q.location ? ` · ${q.location}` : ''}</div>
                <div className="mt-1 flex flex-wrap items-center gap-1">
                  {DEPT_BADGE[q.department] && (
                    <span className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${DEPT_BADGE[q.department].cls}`}>
                      {DEPT_BADGE[q.department].label}
                    </span>
                  )}
                  <span className="rounded-full bg-ink/5 px-2 py-0.5 text-[11px] font-semibold">{STATUS_LABEL[q.status] ?? q.status}</span>
                  <SlaBadge c={q} />
                </div>
              </button>
            )
          })}
        </div>
        <button onClick={exportCsv} disabled={queue.length === 0} data-testid="admin-csv"
          className="border-t border-rule p-3 text-left text-xs font-semibold text-stamp disabled:opacity-40">⬇ Export this list (CSV)</button>
      </aside>

      <main className="flex-1 overflow-y-auto p-6 pr-12">
        {!detail ? <p className="text-ink-soft">{queue.length ? 'Select a complaint.' : ''}</p> : (
          <div className="mx-auto max-w-6xl space-y-5">
            <header className="flex flex-wrap items-start gap-3" data-testid="case-header">
              <div>
                <h1 className="text-2xl font-extrabold">{typeName}{amount ? ` · ₹${amount}` : ''}</h1>
                <p className="text-sm text-ink-soft">
                  {detail.citizen_name ?? 'Citizen'}{detail.phone_masked ? ` · ${detail.phone_masked}` : ''} · {detail.location || 'location not given'}
                  {detail.office ? ` · ${detail.office}` : ''} · <span className="font-mono">{detail.docket_number ?? 'not filed yet'}</span>
                </p>
              </div>
              <div className="ml-auto flex flex-wrap items-center gap-2">
                <Pill tone={STATUS_TONE[detail.status] ?? 'ink'}>{STATUS_LABEL[detail.status] ?? detail.status}</Pill>
                <SlaBadge c={detail} />
                <button onClick={readAloud} data-testid="read-aloud" className="rounded-xl bg-paper-deep px-3 py-1.5 text-sm font-bold text-stamp">🔊 Read aloud</button>
                <button onClick={() => setLetterOpen(true)} data-testid="view-letter" className="rounded-xl border-2 border-stamp px-3 py-1.5 text-sm font-bold text-stamp">📄 Letter</button>
                {(detail.documents ?? []).filter((d: DocMeta) => d.language === 'en').map((d: DocMeta) => (
                  <button key={d.id} onClick={() => downloadDoc(d.id)} data-testid="admin-doc" className="rounded-xl bg-paper-deep px-3 py-1.5 text-sm font-bold text-stamp">
                    ⬇ {d.doc_type === 'complaint_letter' ? 'Letter' : 'Resolution'} PDF</button>))}
              </div>
            </header>

            <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
              <Card>
                <h2 className="text-lg font-extrabold">What the citizen reports</h2>
                {f.issue_summary_en && <p className="mt-2 rounded-xl bg-paper p-3 text-sm italic">“{f.issue_summary_en.field_value}”</p>}
                {['draft', 'awaiting_consent', 'ready_to_submit'].includes(detail.status) && <p className="mt-2 rounded-lg bg-marigold/25 p-2 text-sm">The citizen is still preparing this complaint.</p>}
                <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm" data-testid="case-facts">
                  {Object.values(f).filter((x) => x.field_key !== 'issue_summary_en').map((x) => (
                    <div key={x.field_key} className="contents">
                      <dt className="text-ink-soft">{label(x.field_key, FIELD_LABEL)}</dt>
                      <dd className="font-semibold">{x.field_value}{x.confirmed ? <span className="ml-1 text-xs text-leaf" title="Confirmed by the citizen">✓</span> : ''}</dd>
                    </div>))}
                </dl>
                <h3 className="mt-4 text-sm font-bold">Needs checking</h3>
                <p className="text-xs text-ink-soft">Worked out by fixed rules from the figures above, not by AI. A flag is a reason to check, not a finding.</p>
                {flags.length === 0 ? <p className="mt-1 text-sm">Nothing flagged.</p> : flags.map((fl) => (
                  <div key={fl.code} className="mt-2 rounded-xl bg-ember/10 p-2 text-sm" data-testid="flag">
                    <b>{label(fl.code, FLAG_LABEL)}</b><div className="text-ink/80">{fl.detail}</div></div>))}
                {bill && <img src={API + (bill.payload.url as string)} className="mt-4 max-h-64 rounded-xl border" alt="Bill photo" />}
              </Card>

              <Card>
                <h2 className="text-lg font-extrabold">Your next step</h2>
                {quick.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {quick.map((a) => (
                      <button key={a} disabled={busy} onClick={() => act(a)} data-testid={`act-${a}`}
                        className="rounded-xl bg-paper-deep px-3 py-1.5 text-sm font-bold disabled:opacity-40">{a === 'take' ? '🙋 Assign to me' : '🔍 Mark under review'}</button>))}
                  </div>
                )}
                {available.length === 0 ? (
                  <p className="mt-3 rounded-xl bg-leaf/10 p-3 text-sm" data-testid="no-action">
                    {detail.status === 'resolved' ? 'Resolution sent. Waiting for the citizen to accept or dispute.' :
                      detail.status === 'closed' ? 'Closed.' : detail.status === 'rejected' ? 'Rejected.' :
                        detail.status === 'awaiting_info' ? 'Waiting for the citizen to reply.' : 'Nothing to do on this case right now.'}
                    {detail.voice_update_text && <><br /><span className="text-ink-soft">Spoken to the citizen: “{detail.voice_update_text}”</span></>}
                    {actions.includes('close') && <button disabled={busy} onClick={() => act('close')} data-testid="act-close"
                      className="mt-2 block rounded-lg bg-paper-deep px-3 py-1.5 text-sm font-bold">Close (citizen did not respond)</button>}
                  </p>
                ) : (
                  <>
                    <div className="mt-3 flex rounded-xl bg-paper-deep p-1" role="tablist" data-testid="step-tabs">
                      {available.map(([s, t]) => (
                        <button key={s} role="tab" aria-selected={step === s} onClick={() => { setStep(s); setActErr('') }} data-testid={`step-${s}`}
                          className={`flex-1 rounded-lg px-3 py-1.5 text-sm font-bold ${step === s ? 'bg-sheet text-stamp shadow-sm' : 'text-ink-soft'}`}>{t}</button>))}
                    </div>
                    {step === 'resolve' && canResolve && (
                      <div className="mt-3 grid gap-3" data-testid="resolution-form">
                        <div className="rounded-2xl bg-paper-deep p-3" data-testid="voice-fill">
                          <p className="text-sm font-bold text-ink">Speak once. Steno fills the whole form.</p>
                          <p className="mt-0.5 text-xs text-ink-soft">Say the cause, what was done, when, the result and the reference number, e.g. “Transformer fuse blew. Crew replaced it. Supply restored today at 1:30 pm. Job card JC 4521.”</p>
                          <div className="mt-2 flex flex-wrap items-center gap-2">
                            <Dictate big label="Speak the update" onText={(t) => { const all = (spoken ? spoken + ' ' : '') + t; setSpoken(all); void voiceFill(all) }} />
                            {filling && <span className="text-sm font-semibold text-ink-soft">Filling the form…</span>}
                          </div>
                          <div className="mt-2 flex gap-2">
                            <input value={spoken} onChange={(e) => setSpoken(e.target.value)} placeholder="…or type the update here" data-testid="voice-fill-text"
                              className="min-w-0 flex-1 rounded-xl border border-ink/20 p-2 text-sm" />
                            <button type="button" disabled={filling || !spoken.trim()} onClick={() => void voiceFill(spoken)} data-testid="voice-fill-go"
                              className="rounded-xl bg-sheet px-3 text-sm font-bold text-stamp ring-1 ring-rule disabled:opacity-30">Fill form</button>
                          </div>
                          {fillMsg && <p className="mt-2 text-sm font-semibold text-leaf" role="status" data-testid="voice-fill-msg">{fillMsg}</p>}
                        </div>
                        {fields.filter((fl) => shown(fl, form)).map((fl) => {
                          const err = fieldErr[fl.key]
                          const cls = `mt-1 w-full rounded-xl border p-2 font-normal ${err ? 'border-danger bg-danger/5' : 'border-ink/20'}`
                          const set = (v: string) => setForm({ ...form, [fl.key]: v })
                          return (
                            <label key={fl.key} className="block text-sm font-semibold" data-field={fl.key}>
                              {fl.label}{fl.required ? ' *' : ''}
                              {fl.kind === 'choice' ? (
                                <select value={form[fl.key] ?? ''} onChange={(e) => set(e.target.value)} className={cls} aria-invalid={!!err}>
                                  <option value="">Choose…</option>
                                  {fl.options.map((o) => <option key={o} value={o}>{o}</option>)}
                                </select>
                              ) : fl.kind === 'text' ? (
                                <textarea value={form[fl.key] ?? ''} onChange={(e) => set(e.target.value)} rows={2} className={cls} aria-invalid={!!err} />
                              ) : (
                                <input value={form[fl.key] ?? ''} onChange={(e) => set(e.target.value)} aria-invalid={!!err}
                                  type={fl.kind === 'datetime' ? 'datetime-local' : 'text'} inputMode={fl.kind === 'amount' ? 'decimal' : undefined} className={cls} />
                              )}
                              {err && <span className="mt-0.5 block text-xs font-bold text-danger" role="alert">{err}</span>}
                            </label>
                          )
                        })}
                        <label className="block text-sm font-semibold">
                          <span className="flex items-center justify-between">Note to the citizen * <Dictate onText={(t) => setNote((n) => (n ? n + ' ' : '') + t)} /></span>
                          <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={3} data-testid="resolution-note"
                            placeholder="What you found and what you did, with numbers or dates" className="mt-1 w-full rounded-xl border border-ink/20 p-2 font-normal" />
                        </label>
                        {decision && (touched || note || Object.keys(form).length > 0) && (
                          <ul className="space-y-1" data-testid="closure-checklist">
                            {Object.entries(decision.checklist).map(([kk, v]) => (
                              <li key={kk} className={`flex items-center gap-2 rounded-lg p-2 text-sm font-semibold ${v ? 'bg-leaf/10 text-leaf' : 'bg-ember/10 text-ember'}`}>{v ? '✓' : '✗'} {CHECK_LABEL[kk] ?? kk}</li>))}
                          </ul>
                        )}
                        {result && !result.allowed && <p className="rounded-xl bg-ember p-3 text-sm font-bold text-white" role="alert" data-testid="blocked">Not accepted: {result.officer_warning}</p>}
                        <button disabled={busy} onClick={submit} data-testid="submit-resolution" className="w-full rounded-xl bg-stamp py-3 font-extrabold text-white disabled:opacity-30">
                          Send resolution (spoken to the citizen in {LANG_NAME[detail.language] ?? detail.language})
                        </button>
                      </div>
                    )}
                    {step !== 'resolve' && (
                      <div className="mt-3 grid gap-2">
                        <label className="block text-sm font-semibold">
                          <span className="flex items-center justify-between">{step === 'reject' ? 'Reason for rejecting *' : 'Question for the citizen *'}
                            <Dictate onText={(t) => setNote((n) => (n ? n + ' ' : '') + t)} /></span>
                          <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={3} data-testid="action-note"
                            className="mt-1 w-full rounded-xl border border-ink/20 p-2 font-normal" />
                        </label>
                        <button disabled={busy || !note.trim()} onClick={() => act(step, note)} data-testid={`act-${step}`}
                          className={`w-full rounded-xl py-3 font-extrabold disabled:opacity-30 ${step === 'reject' ? 'border-2 border-danger text-danger' : 'bg-stamp text-white'}`}>
                          {step === 'reject' ? 'Reject complaint' : 'Send question to citizen'}</button>
                      </div>
                    )}
                    {actErr && <p className="mt-2 text-sm font-semibold text-danger" role="alert">{actErr}</p>}
                  </>
                )}
                {result && result.allowed && <p className="mt-2 rounded-xl bg-leaf p-3 text-sm font-bold text-white">Sent. The citizen will hear it in {LANG_NAME[detail.language] ?? detail.language} and can accept or dispute.</p>}
              </Card>
            </div>

            <div className="grid grid-cols-1 gap-3 xl:grid-cols-2">
              <More title={`Conversation with Steno (${(detail.messages ?? []).filter((m: AdminMsg) => m.text).length})`} testid="more-chat">
                <div className="max-h-96 space-y-2 overflow-y-auto" data-testid="admin-conversation">
                  {(detail.messages ?? []).filter((m: AdminMsg) => m.text).map((m: AdminMsg, i: number) => (
                    <div key={i} className={`flex ${m.role === 'citizen' || m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                      <div className={`max-w-[85%] whitespace-pre-line rounded-2xl px-3 py-2 text-sm ${m.role === 'citizen' || m.role === 'user' ? 'bg-stamp text-white' : 'bg-paper-deep text-ink'}`}>{m.text}</div>
                    </div>))}
                  {!detail.messages?.length && <p className="text-sm text-ink-soft">No messages.</p>}
                </div>
              </More>
              <More title={`History (${detail.history?.length ?? 0})`} testid="more-history">
                <ol className="border-l-2 border-rule pl-4" data-testid="admin-history">
                  {(detail.history ?? []).map((h: Hist, i: number) => (
                    <li key={i} className="relative mb-3">
                      <span className="absolute -left-[23px] top-1 h-3 w-3 rounded-full bg-stamp" aria-hidden />
                      <div className="text-sm"><b>{STATUS_LABEL[h.to] ?? h.to}</b> · {h.by}</div>
                      <div className="text-xs text-ink-soft">{new Date(h.at).toLocaleString()}</div>
                      {h.note && <div className="mt-0.5 text-sm italic">“{h.note}”</div>}
                    </li>))}
                </ol>
              </More>
              <More title="Escalation route if not resolved">
                <ol className="space-y-1 text-sm">
                  {detail.route?.map((r: any) => (
                    <li key={r.stage} className={`rounded-lg px-2 py-1 ${detail.officer_action?.escalation?.stage === r.stage ? 'bg-ember text-white' : 'bg-ink/5'}`}>{r.forum} · {r.days} days</li>))}
                </ol>
              </More>
              <More title="Look up a rule">
                <RightsPanel lang="en" caseId={detail.id} compact />
              </More>
              <More title="Demo tools (simulated, not real deadlines)" testid="demo-tools">
                <button disabled={detail.status !== 'submitted'} onClick={async () => setDetail({ ...detail, ...(await api.demoClock(detail.id, 16)) })}
                  className="rounded-lg bg-ink px-3 py-2 text-sm font-bold text-white disabled:opacity-30">⏩ Simulate 16 days passing</button>
                <p className="mt-1 text-xs text-ink-soft">Tagged demo_simulation. Real timestamps are unchanged. Simulated so far: {detail.clock_offset_days ?? 0} days.</p>
              </More>
            </div>
          </div>
        )}
      </main>
      {letterOpen && sel && <LetterSheet caseId={sel} lang="en" onClose={() => setLetterOpen(false)} />}
      <InspectorDrawer caseId={sel} />
    </div>
  )
}
