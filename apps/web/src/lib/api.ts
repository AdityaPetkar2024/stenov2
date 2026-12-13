import { authHeader, clearSession } from './session'

export const API = (import.meta.env.VITE_API_URL as string | undefined) ?? '/api'

export type Lang = 'kn' | 'hi' | 'en'
export type Field = { field_key: string; field_value: string; origin: string; confirmed: boolean }
export type CaseEvent = { event_type: string; event_source: string; payload: Record<string, unknown>; created_at: string }
export type Flag = { code: string; detail: string; rule: string }
export type Case = {
  id: string; language: Lang; status: string; next_actor: string; docket_number?: string | null; taluk?: string | null
  missing_evidence: string[]; audit_result: { flags?: Flag[]; metrics?: Record<string, number | null>; summary_note?: string }
  claim_check: Record<string, unknown>; officer_action: Record<string, any>; voice_update_text?: string | null
  voice_update_audio_url?: string | null; clock_offset_days?: number; created_at: string; updated_at: string
  fields?: Field[] | Record<string, string>; events?: CaseEvent[]; interview?: { missing_fields: string[]; show_missing?: string[]; ready?: boolean; needs_bill_photo?: boolean; card_id?: string; card_label?: Record<string, string> }
}

export class ApiError extends Error { status: number; constructor(status: number, msg: string) { super(msg); this.status = status } }

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(API + path, { ...init, headers: { ...(init?.headers || {}), ...authHeader(path) } })
  if (!r.ok) {
    let msg = r.statusText
    try { const j = await r.json(); msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail ?? j) } catch { /* not json */ }
    if (r.status === 401 && !path.startsWith('/auth/')) { const off = path.startsWith('/admin'); clearSession(off ? 'officer' : 'citizen'); window.location.assign(off ? '/admin' : '/login') }
    throw new ApiError(r.status, msg)
  }
  return r.json()
}
const adminQuery = (f: AdminFilter) => new URLSearchParams(Object.entries(f).filter(([, v]) => v) as [string, string][]).toString()
/** A file name that matches what the browser recorded (Chrome: webm, Safari: mp4, Firefox: ogg). */
const clipName = (b: Blob) => `clip.${/mp4|m4a/.test(b.type) ? 'm4a' : /ogg/.test(b.type) ? 'ogg' : /wav/.test(b.type) ? 'wav' : 'webm'}`
const json = (body: unknown): RequestInit => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

export type Choice = { kind: 'language' | 'department' | 'answer' | 'skip' | 'feedback' | 'case'; value: string; label?: string }
export type Message = {
  id: string; sender: 'user' | 'assistant' | 'system'; message_type: 'intake' | 'rag_answer' | 'status_update'
  content: string; audio_url?: string | null; created_at: string
  citations: { chunk_id: string; section_ref: string; doc_title: string; verbatim_quote: string; source_url: string; verified_at: string }[]
  options: { choices?: Choice[]; actions?: ('whatsapp' | 'file')[]; photo?: boolean; field?: string; readback?: string
    flags?: string[]; claim_check_passed?: boolean; letter_case?: string; open_case?: string; can_answer?: boolean; refusal_reason?: string; receipt?: boolean }
}
export type Conversation = Case & {
  title: string; department: string; card_id: string; messages: Message[]; card_label: Record<string, string>
  needs_bill_photo: boolean; intake_state: { step?: string; asked?: string | null; readback?: string | null }
}
export type Letter = {
  from: string[]; date: string; ref: string; to: string[]; to_source?: { chunk_id: string; url?: string; match?: string } | null
  subject: string; salutation: string; intro: string; facts: string[]; figures: string[]; narrative?: string
  evidence: string[]; prayer: string[]; declaration: string; signature: string[]; ipgrs_category?: string
}
export type LetterLabels = Record<'from' | 'to' | 'date' | 'ref' | 'subject' | 'facts' | 'figures' | 'narrative' | 'relief' | 'enclosures' | 'declaration' | 'ipgrs' | 'signature' | 'official_source', string>
export type LetterResponse = { case_id: string; status: string; docket_number?: string | null; letter: Letter & { language?: Lang; labels?: LetterLabels; untranslated?: string[] }
  language: Lang; languages: Lang[]; document_id?: string | null; text: string; text_en: string
  text_kn: string; claim_check: { passed: boolean }; helpline: string; escalation_route: { stage: string; forum: string; days?: number }[] }
export type AdminFilter = { scope?: string; department?: string; location?: string; q?: string; sort?: string }
export type AdminCase = Case & { department: string; card_id: string; location: string; place?: string | null
  district?: string | null; office?: string | null; division?: string | null; stage: string; title?: string
  assigned_to?: string | null; demo_days?: number
  citizen_name?: string; phone_masked?: string; filed_at?: string | null; sla_days?: number | null; sla_days_left?: number | null; overdue?: boolean }
export type AdminKpis = { total: number; todo: number; waiting: number; done: number; new: number; pending: number; under_review: number; in_progress: number; awaiting_info: number; overdue: number; due_soon: number; resolved: number; closed: number; drafting: number }
export type AdminFacets = { kpis?: AdminKpis; total: number; stages: Record<string, number>; departments: Record<string, number>
  locations: { label: string; count: number }[] }
export type StatusStep = { at: string; from: string | null; to: string; by: string; note: string }
export type Grievance = { id: string; title: string; docket_number?: string | null; department: string; card_id: string
  card_label: Record<string, string>; status: string; next_actor: string; created_at: string; updated_at: string; filed_at?: string | null
  assigned_to?: string | null; latest_update?: { text: string; at: string } | null; history: StatusStep[]
  escalation_route: { stage: string; forum: string; days: number }[] }
export type Notice = { case_id: string; title: string; docket_number?: string | null; text: string; at: string; status: string }
export type Directory = { helplines: { department: string; name: string; phone: string }[]
  bescom: { unit: string; subdivision: string; division: string; circle: string; areas: string[]; station?: string | null; source_url?: string }[]
  food: { title: string; address: string; phone: string; source_url?: string }[]
  khata?: { aro: string; zone: string; wards: string[]; source_url?: string }[] }
export type DocMeta = { id: string; case_id: string; doc_type: 'complaint_letter' | 'resolution_notice'; language: Lang; title: string
  version: number; created_at: string; docket_number?: string | null; official: boolean }
export type Notice2 = { labels: Record<string, string>; docket_number?: string | null; complaint: string; officer: string; date?: string
  form: { label: string; value: string }[]; note: string; message: string; next_forum: string; untranslated: string[] }
export type ShareMethod = 'share_sheet' | 'download' | 'whatsapp_link'
export type ShareOutcome = 'handed_over' | 'cancelled' | 'unsupported' | 'downloaded'
export type HistoryItem = { id: string; title: string; status: string; next_actor: string; department: string; docket_number?: string | null; updated_at: string; created_at: string }

export const api = {
  loginCitizen: (phone: string, name?: string) => req<{ token: string; role: 'citizen'; name: string; phone_masked: string }>('/auth/citizen', json({ phone, name })),
  otpSend: (phone: string) => req<{ sent: boolean; resend_after_s: number; expires_in_s: number; phone_masked: string }>('/auth/otp/send', json({ phone })),
  otpVerify: (phone: string, code: string, name?: string) => req<{ token: string; role: 'citizen'; name: string; phone_masked: string }>('/auth/otp/verify', json({ phone, code, name })),
  loginOfficer: (officer_id: string, pin: string, department: string) => req<{ token: string; role: 'officer'; name: string; department: string; department_label: string }>('/auth/officer', json({ officer_id, pin, department })),
  adminAction: (id: string, action: string, note = '') => req<any>(`/admin/cases/${id}/action`, json({ action, note })),
  listenLogin: (blob: Blob, language: Lang) => { const f = new FormData(); f.append('audio', blob, clipName(blob)); f.append('language', language); return req<{ transcript: string; phone: string | null }>('/auth/listen', { method: 'POST', body: f }) },
  newChat: (language: Lang, language_chosen = false) => req<Conversation>('/chat/new', json({ language, language_chosen })),
  chatLanguage: (id: string, language: Lang) => req<Conversation>(`/chat/${id}/language`, json({ language })),
  letter: (id: string, lang?: Lang) => req<LetterResponse>(`/chat/${id}/letter${lang ? `?lang=${lang}` : ''}`),
  myDocuments: () => req<DocMeta[]>('/me/documents'),
  readDocument: (id: string) => req<DocMeta & { content: any }>(`/documents/${id}`),
  documentShared: (id: string, method: ShareMethod, outcome: ShareOutcome) => req<{ status: string }>(`/documents/${id}/shared`, json({ method, outcome })),
  /** The stored PDF as a File (for download or the phone's share menu). */
  documentPdf: async (id: string): Promise<File> => {
    const r = await fetch(`${API}/documents/${id}/pdf`, { headers: authHeader(`/documents/${id}/pdf`) })
    if (!r.ok) throw new ApiError(r.status, r.statusText)
    const name = /filename="([^"]+)"/.exec(r.headers.get('content-disposition') || '')?.[1] || 'Steno-letter.pdf'
    return new File([await r.blob()], name, { type: 'application/pdf' })
  },
  history: () => req<HistoryItem[]>('/chat'),
  chat: (id: string) => req<Conversation>(`/chat/${id}`),
  turn: (id: string, body: { text?: string; choice?: Choice }) => req<Conversation>(`/chat/${id}/turn`, json(body)),
  turnAudio: (id: string, blob: Blob) => { const f = new FormData(); f.append('audio', blob, clipName(blob)); return req<Conversation & { transcript: string }>(`/chat/${id}/turn-audio`, { method: 'POST', body: f }) },
  chatPhoto: (id: string, file: File) => { const f = new FormData(); f.append('photo', file); return req<Conversation>(`/chat/${id}/photo`, { method: 'POST', body: f }) },
  fileChat: (id: string) => req<Conversation>(`/chat/${id}/file`, { method: 'POST' }),
  whatsapp: (id: string, phone?: string) => req<{ text: string; url: string }>(`/chat/${id}/whatsapp${phone ? `?phone=${encodeURIComponent(phone)}` : ''}`),
  whatsappShared: (id: string) => req<Conversation>(`/chat/${id}/whatsapp/shared`, { method: 'POST' }),
  chatReadAloud: (id: string) => req<{ text: string; audio_url?: string | null; language: Lang }>(`/chat/${id}/read-aloud`),
  health: () => req<any>('/health'),
  myGrievances: () => req<Grievance[]>('/me/grievances'),
  myNotifications: () => req<Notice[]>('/me/notifications'),
  directory: () => req<Directory>('/directory'),
  createCase: (language: Lang, text?: string) => req<Case>('/cases', json({ language, text })),
  getCase: (id: string) => req<Case>(`/cases/${id}`),
  speak: (id: string, text: string) => req<Case>(`/cases/${id}/speak`, json({ text })),
  speakAudio: (id: string, blob: Blob) => { const f = new FormData(); f.append('audio', blob, clipName(blob)); return req<Case & { transcript: string }>(`/cases/${id}/speak-audio`, { method: 'POST', body: f }) },
  correct: (id: string, body: { utterance?: string; field_key?: string; value?: string; focus_field?: string }) => req<Case & { correction?: any }>(`/cases/${id}/fields/correct`, json(body)),
  bill: (id: string, file: File) => { const f = new FormData(); f.append('photo', file); return req<Case & { vision: any }>(`/cases/${id}/bill`, { method: 'POST', body: f }) },
  draft: (id: string) => req<any>(`/cases/${id}/draft`, { method: 'POST' }),
  setLanguage: (id: string, language: Lang) => req<Case>(`/cases/${id}/language`, json({ language })),
  approve: (id: string) => req<Case>(`/cases/${id}/approve`, { method: 'POST' }),
  receipt: (id: string, receipt_number: string) => req<Case>(`/cases/${id}/receipt`, json({ receipt_number })),
  feedback: (id: string, decision: 'accept' | 'dispute') => req<Case>(`/cases/${id}/feedback`, json({ decision })),
  readAloud: (id: string) => req<{ text: string; audio_url?: string | null; language: Lang }>(`/cases/${id}/read-aloud`),
  traces: (id: string) => req<any[]>(`/cases/${id}/traces`),
  adminCases: (f: AdminFilter = {}) => req<AdminCase[]>('/admin/cases?' + adminQuery(f)),
  adminCsv: async (f: AdminFilter = {}) => {
    const r = await fetch(`${API}/admin/export.csv?${adminQuery(f)}`, { headers: authHeader('/admin') })
    if (!r.ok) throw new Error(r.statusText)
    return r.blob()
  },
  adminFacets: () => req<AdminFacets>('/admin/facets'),
  adminCase: (id: string) => req<AdminCase & { route: any[]; traces: any[]; messages?: { role: string; text: string; kind?: string; created_at?: string }[] }>(`/admin/cases/${id}`),
  voiceFill: (id: string, text: string) => req<{ values: Record<string, string>; note: string; filled: string[]; missing: string[]; source: string }>(`/admin/cases/${id}/voice-fill`, json({ text })),
  resolve: (id: string, body: { resolution_note: string; form?: Record<string, string>; dry_run?: boolean }) => req<{ decision: any; case: Case }>(`/admin/cases/${id}/resolve`, json(body)),
  demoClock: (id: string, days = 16) => req<Case>(`/admin/cases/${id}/demo-clock`, json({ days })),
  ask: (question: string, language: Lang, case_id?: string) => req<any>('/rights/ask', json({ question, language, case_id })),
}

export const audioUrl = (u?: string | null) => (u ? (u.startsWith('http') ? u : API + u) : null)

export function fieldsOf(c?: Case | null): Record<string, Field> {
  const out: Record<string, Field> = {}
  if (!c?.fields) return out
  if (Array.isArray(c.fields)) for (const f of c.fields) out[f.field_key] = f
  else for (const [k, v] of Object.entries(c.fields)) out[k] = { field_key: k, field_value: v, origin: '', confirmed: true }
  return out
}
