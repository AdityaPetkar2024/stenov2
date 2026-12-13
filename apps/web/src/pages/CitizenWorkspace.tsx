import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import ChatHistorySidebar, { WhoBadge } from '../components/ChatHistorySidebar'
import InspectorDrawer, { lastRag } from '../components/InspectorDrawer'
import LangSelect from '../components/LangSelect'
import LetterSheet from '../components/LetterSheet'
import ProfileMenu from '../components/ProfileMenu'
import VoiceAgentBar from '../components/VoiceAgentBar'
import { Pill, SpeakerIcon } from '../components/ui'
import { api, fieldsOf, type Choice, type Conversation, type HistoryItem, type Lang, type Message } from '../lib/api'
import { t } from '../lib/i18n'
import { useLang } from '../lib/lang'
import { shrinkImage } from '../lib/image'
import { useLive } from '../lib/live'
import { clearSession, getSession } from '../lib/session'
import { useVoiceMode, useVoiceState } from '../lib/useVoiceMode'
import { listen, markServerSttDown, setProcessing, speak, speakAll, stopSpeaking, type Listener } from '../lib/voice'

const HIDE = new Set(['issue_summary_en', 'arrears_since'])
const OFFICER_SIDE = ['submitted', 'reopened', 'escalated', 'under_review', 'in_progress', 'awaiting_info', 'resolved']
const LETTER_READY = ['awaiting_consent', 'ready_to_submit', 'submitted', 'reopened', 'escalated', 'under_review', 'in_progress', 'awaiting_info', 'resolved', 'closed', 'rejected']
const SIDE_KEY = 'steno.sidebar'

export default function CitizenWorkspace() {
  const nav = useNavigate()
  const session = getSession('citizen')
  const voiceMode = useVoiceMode()
  const voice = useVoiceState()
  const [lang, setLang] = useLang()
  const [history, setHistory] = useState<HistoryItem[]>([])
  const [historyLoading, setHistoryLoading] = useState(true)
  const [conv, setConv] = useState<Conversation | null>(null)
  const [busy, setBusy] = useState(false)
  const [reading, setReading] = useState(false)
  const [photoBusy, setPhotoBusy] = useState(false)
  // hands-free: once the citizen taps the mic, Steno listens again by itself after every reply
  const [handsFree, setHandsFree] = useState(false)
  const misses = useRef(0)
  const [voiceOn, setVoiceOn] = useState(localStorage.getItem('steno.voice') !== 'off')
  const [side, setSide] = useState(false)
  const [collapsed, setCollapsed] = useState(localStorage.getItem(SIDE_KEY) === 'collapsed')
  const [wa, setWa] = useState<{ phone: string; url?: string } | null>(null)
  const [letterOpen, setLetterOpen] = useState(false)
  const [letterCase, setLetterCase] = useState<string | null>(null)
  const [receipt, setReceipt] = useState('')
  const [err, setErr] = useState('')
  const seen = useRef<Set<string>>(new Set())
  const rec = useRef<Listener | null>(null)
  const inited = useRef(false)
  const endRef = useRef<HTMLDivElement>(null)
  const voiceOnRef = useRef(voiceOn)
  useEffect(() => { voiceOnRef.current = voiceOn }, [voiceOn])

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [conv?.messages.length, busy])
  useEffect(() => () => { rec.current?.cancel(); stopSpeaking() }, [])

  const show = useCallback((c: Conversation, initial = false) => {
    const fresh = c.messages.filter((m) => m.sender === 'assistant' && !seen.current.has(m.id))
    c.messages.forEach((m) => seen.current.add(m.id))
    setConv(c); localStorage.setItem('steno.chat', c.id)
    if (c.messages.some((m) => m.message_type === 'rag_answer')) lastRag.trace = undefined
    // one queue, one player: new replies are read in order and a later reply cancels the rest
    if (!initial && voiceOnRef.current && fresh.length) speakAll(fresh.map((m) => ({ text: m.content, url: m.audio_url })), c.language)
  }, [])

  const refreshHistory = () => api.history().then(setHistory).catch(() => {}).finally(() => setHistoryLoading(false))

  async function newChat() {
    setSide(false); setErr(''); setWa(null); setLetterOpen(false)
    stopSpeaking()
    const c = await api.newChat(lang, true)
    seen.current = new Set()
    show(c)
    refreshHistory()
  }

  async function open(id: string, allowReplaceStale = false) {
    setSide(false); setErr(''); setWa(null); setLetterOpen(false)
    stopSpeaking()
    let c = await api.chat(id)
    // Replace untouched legacy drafts that still hold old department buttons or example-heavy greetings
    if (allowReplaceStale && c.status === 'draft' && c.messages.length === 1 &&
        ((c.messages[0].options?.choices ?? []).some((ch) => ch.kind === 'department') ||
         /for example:|which department|ಉದಾಹರಣೆಗೆ:|ಯಾವ ಇಲಾಖೆ|जैसे:|किस विभाग/i.test(c.messages[0].content))) {
      return newChat()
    }
    seen.current = new Set()
    show(c, true)
    if (c.language !== lang && !['closed', 'rejected'].includes(c.status)) {
      c = await api.chatLanguage(c.id, lang)
      show(c, true)
    }
  }

  useEffect(() => {
    if (!session) { nav('/login?as=citizen', { replace: true }); return }
    if (inited.current) return  // StrictMode runs effects twice in dev: never open two chats
    inited.current = true
    api.history().then(async (h) => {
      setHistory(h); setHistoryLoading(false)
      // /app?case=<id> (from My Grievances or Notifications) opens that complaint's conversation
      const asked = new URLSearchParams(window.location.search).get('case')
      const saved = asked || localStorage.getItem('steno.chat')
      const keep = h.find((x) => x.id === saved) ?? h.find((x) => x.status === 'draft')
      if (asked) window.history.replaceState(null, '', '/app')
      if (keep) open(keep.id, !asked); else newChat()
    }).catch(() => setHistoryLoading(false))
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // the officer's reply arrives on its own: poll (or Supabase Realtime) while the case is with the officer
  useLive(() => {
    if (!conv || !OFFICER_SIDE.includes(conv.status)) return
    api.chat(conv.id).then((c) => { if (c.messages.length !== conv.messages.length || c.status !== conv.status) { show(c); refreshHistory() } }).catch(() => {})
  }, [conv?.id, conv?.status, conv?.messages.length], 3000)

  // show the citizen's own words at once, before the server answers
  function optimistic(content: string) {
    setConv((c) => c ? { ...c, messages: [...c.messages, { id: `pending-${Date.now()}`, sender: 'user', message_type: 'intake', content,
      created_at: new Date().toISOString(), citations: [], options: {} } as Message] } : c)
  }

  async function run(p: Promise<Conversation>) {
    setBusy(true); setErr('')
    try { const c = await p; show(c); refreshHistory() } catch (e) { setErr((e as Error).message) } finally { setBusy(false); setProcessing(false) }
  }
  const sendText = (text: string) => { if (!conv) return; optimistic(text); run(api.turn(conv.id, { text })) }
  const sendChoice = (choice: Choice) => { if (!conv) return; optimistic(choice.label ?? choice.value); run(api.turn(conv.id, { choice })) }
  async function sendPhoto(f: File) {
    if (!conv) return
    optimistic('📷'); setPhotoBusy(true)
    try { await run(api.chatPhoto(conv.id, await shrinkImage(f))) } finally { setPhotoBusy(false) }
  }

  function changeLang(l: Lang) {
    setLang(l)
    if (conv && conv.language !== l) run(api.chatLanguage(conv.id, l))
  }

  function startListening(auto = false) {
    if (!conv || busy || rec.current) return
    setErr('')
    const id = conv.id
    let heard = false
    rec.current = listen(lang, voiceMode, ({ text, blob }) => {
      heard = true; misses.current = 0
      if (text) sendText(text)
      else if (blob) { setProcessing(true); sendAudio(id, blob) }
    }, () => {
      rec.current = null
      if (!heard && ++misses.current >= 2) { setHandsFree(false); misses.current = 0 }  // silence twice: pause
    }, (kind) => { setHandsFree(false); setErr(t(lang, kind === 'denied' ? 'ws.mic_denied' : 'ws.mic_error')) }, { auto })
  }

  async function sendAudio(id: string, blob: Blob) {
    setBusy(true); setErr('')
    try { const c = await api.turnAudio(id, blob); show(c); refreshHistory() }
    catch (e) {
      const m = (e as Error).message || ''
      if (/nothing heard/i.test(m)) setErr(t(lang, 'ws.not_heard'))
      else { markServerSttDown(); setErr(t(lang, 'ws.stt_fallback')) }   // Sarvam STT failed: the next listen uses the browser's
    } finally { setBusy(false); setProcessing(false) }
  }

  function mic() {
    if (voice === 'speaking') { stopSpeaking(); setHandsFree(true); return }   // barge in: stop Steno, listen
    if (rec.current) { rec.current.stop(); return }   // tap while listening: send now; hands-free stays on (pill turns it off)
    if (!conv || busy) return
    misses.current = 0
    setHandsFree(true)
    startListening()
  }

  // the loop: reply done (spoken or shown) -> listen again
  useEffect(() => {
    if (!handsFree || busy || letterOpen || voice !== 'idle' || rec.current) return
    const h = window.setTimeout(() => startListening(true), 400)
    return () => window.clearTimeout(h)
  }, [handsFree, busy, voice, letterOpen, conv?.messages.length]) // eslint-disable-line react-hooks/exhaustive-deps

  async function readAloud() {
    if (!conv) return
    setReading(true)
    try { const r = await api.chatReadAloud(conv.id); await speak(r.text, r.language, r.audio_url) } finally { setReading(false) }
  }

  async function openWhatsApp() {
    if (!conv || !wa) return
    const r = await api.whatsapp(conv.id, wa.phone || undefined)
    window.open(r.url, '_blank', 'noopener')
    setWa(null)
    run(api.whatsappShared(conv.id))
  }

  function toggleCollapsed() {
    const v = !collapsed
    setCollapsed(v); localStorage.setItem(SIDE_KEY, v ? 'collapsed' : 'open')
  }
  function setVoice(v: boolean) {
    setVoiceOn(v); localStorage.setItem('steno.voice', v ? 'on' : 'off'); if (!v) stopSpeaking()
  }
  const closeLetter = useCallback(() => { setLetterOpen(false); setLetterCase(null) }, [])
  const logout = () => { stopSpeaking(); clearSession(); nav('/', { replace: true }) }

  const sidebar = (
    <ChatHistorySidebar lang={lang} items={history} activeId={conv?.id} open={side} collapsed={collapsed} loading={historyLoading}
      onClose={() => setSide(false)} onCollapse={toggleCollapsed} onSelect={open} onNew={newChat} onLogout={logout}
      who={session?.name || session?.phone_masked} />
  )

  if (!conv) {
    return (
      <div className={`min-h-full ${collapsed ? '' : 'md:pl-80'}`}>
        {sidebar}
        <main className="mx-auto max-w-2xl px-4 pt-6" aria-busy="true" data-testid="chat-skeleton">
          <div className="skeleton h-8 w-1/2" />
          {[80, 60, 90, 45].map((w, i) => <div key={i} className={`skeleton mt-5 h-16 ${i % 2 ? 'ml-auto' : ''}`} style={{ width: `${w}%` }} />)}
        </main>
      </div>
    )
  }
  const fields = fieldsOf(conv)
  const lastBot = [...conv.messages].reverse().find((m) => m.sender === 'assistant')
  const typed = !['language', 'department', 'describe'].includes(conv.intake_state?.step ?? 'language')
  const photoMissing = typed && conv.needs_bill_photo && (conv.missing_evidence ?? []).includes('bill_photo')
  const label = typed ? (conv.card_label?.[lang] ?? conv.card_label?.en) : undefined
  const letterReady = conv.intake_state?.step === 'done' || LETTER_READY.includes(conv.status)

  return (
    <div className={`min-h-full ${collapsed ? '' : 'md:pl-80'}`}>
      {sidebar}

      <header className="sticky top-0 z-10 flex items-center gap-2 border-b border-rule bg-paper/90 px-3 py-2.5 backdrop-blur sm:gap-3">
        <button onClick={() => setSide(true)} className="grid h-11 w-11 place-items-center rounded-xl bg-paper-deep text-xl text-stamp md:hidden" aria-label={t(lang, 'ws.menu')}>☰</button>
        {collapsed && (
          <button onClick={toggleCollapsed} className="hidden h-11 w-11 place-items-center rounded-xl bg-paper-deep text-stamp md:grid" aria-label={t(lang, 'ws.show_sidebar')} title={t(lang, 'ws.show_sidebar')}>
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="3" /><path d="M9 4v16M13 10l2 2-2 2" /></svg>
          </button>
        )}
        {collapsed && <button onClick={newChat} className="hidden min-h-11 rounded-xl bg-stamp px-3 font-bold text-white md:block">＋ {t(lang, 'ws.new_chat')}</button>}
        <div className="min-w-0 flex-1">
          <div className="truncate text-lg font-extrabold text-stamp">{conv.title || t(lang, 'ws.new_chat')}</div>
          {conv.docket_number && <div className="truncate font-mono text-xs text-ink-soft">{conv.docket_number}</div>}
        </div>
        <span className="hidden sm:inline-flex"><WhoBadge status={conv.status} nextActor={conv.next_actor} lang={lang} big /></span>
        <span className="hidden lg:block"><LangSelect value={lang} onChange={changeLang} compact /></span>
        <ProfileMenu session={session} lang={lang} onLang={changeLang} history={history} voiceOn={voiceOn} onVoice={setVoice} onLogout={logout} />
      </header>

      <main className="mx-auto max-w-2xl px-4 pb-64 pt-4">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <span className="sm:hidden"><WhoBadge status={conv.status} nextActor={conv.next_actor} lang={lang} /></span>
          {label && <Pill tone="ink">🗂 {label}</Pill>}
          {label && conv.needs_bill_photo && (photoMissing
            ? <button onClick={() => document.getElementById('bill-photo-input')?.click()} className="min-h-11 rounded-full bg-marigold/40 px-3 text-sm font-bold text-ink">📷 {t(lang, 'ws.photo_missing')}</button>
            : <Pill tone="leaf">✓ {t(lang, 'ws.photo_added')}</Pill>)}
          {letterReady && <button onClick={() => setLetterOpen(true)} data-testid="view-letter-top"
            className="ml-auto min-h-11 rounded-xl border-2 border-stamp bg-sheet px-3 font-bold text-stamp">📄 {t(lang, 'letter.view')}</button>}
        </div>

        <div className="flex flex-col gap-4">
          {conv.messages.map((m) => (
            <Bubble key={m.id} m={m} lang={lang} isLast={m.id === lastBot?.id} busy={busy} conv={conv}
              onChoice={sendChoice} onFile={() => run(api.fileChat(conv.id))} onWhatsApp={() => setWa({ phone: '' })}
              onLetter={() => setLetterOpen(true)} onLetterCase={(id) => { setLetterCase(id); setLetterOpen(true) }} onOpenCase={(id) => open(id)} onSpeak={() => speak(m.content, conv.language, m.audio_url)} />
          ))}
          {busy && (
            <div className="flex items-center gap-2 self-start text-ink-soft" aria-live="polite">
              <span className="voice-dot processing" aria-hidden="true" /> {photoBusy ? t(lang, 'ws.reading_photo') : voice === 'processing' ? t(lang, 'ws.voice_processing') : t(lang, 'ws.thinking')}
            </div>
          )}
          {err && <div className="self-start rounded-xl bg-[#FFF1CF] px-3 py-2 text-[#6B4600]" role="alert">{err}</div>}
        </div>

        {wa && (
          <div className="mt-4 rounded-2xl bg-sheet p-4 ring-1 ring-rule">
            <label className="block text-sm font-semibold text-ink-soft">{t(lang, 'ws.wa_to')}
              <input value={wa.phone} onChange={(e) => setWa({ phone: e.target.value })} inputMode="numeric"
                className="mt-1 block min-h-14 w-full rounded-2xl border-[1.5px] border-rule bg-paper px-4 font-mono text-2xl outline-none focus:border-stamp-bright" />
            </label>
            <button onClick={openWhatsApp} className="mt-3 min-h-14 w-full rounded-2xl bg-[#1E9E5A] text-xl font-extrabold text-white">🟢 {t(lang, 'ws.open_whatsapp')}</button>
          </div>
        )}

        {conv.status === 'ready_to_submit' && (
          <form className="mt-4 flex gap-2" onSubmit={(e) => { e.preventDefault(); if (receipt.trim()) { sendText(receipt.trim()); setReceipt('') } }}>
            <input value={receipt} onChange={(e) => setReceipt(e.target.value)} placeholder={t(lang, 'ws.receipt')}
              className="min-h-14 flex-1 rounded-2xl border-[1.5px] border-rule bg-sheet px-4 font-mono text-xl" />
            <button className="rounded-2xl bg-stamp px-5 text-xl font-bold text-white">✓</button>
          </form>
        )}

        {Object.keys(fields).filter((k) => !HIDE.has(k)).length > 0 && (
          <details className="mt-6 rounded-2xl bg-sheet ring-1 ring-rule">
            <summary className="cursor-pointer px-4 py-3 font-semibold text-ink-soft">{t(lang, 'ws.details')}</summary>
            <div className="grid grid-cols-2 border-t border-paper-deep">
              {Object.keys(fields).filter((k) => !HIDE.has(k)).map((k) => (
                <div key={k} className="border-b border-r border-paper-deep px-3 py-2">
                  <div className="text-xs text-ink-soft">{t(lang, `field.${k}`)}{fields[k].confirmed ? ' ✓' : ''}</div>
                  <div className="break-words text-[16px]">{fields[k].field_value}</div>
                </div>
              ))}
            </div>
          </details>
        )}
        <div ref={endRef} />
      </main>

      <VoiceAgentBar lang={lang} voice={voice} busy={busy} onMic={mic} onText={sendText} reading={reading} wide={collapsed}
        handsFree={handsFree} onHandsFree={(v) => { setHandsFree(v); if (!v) rec.current?.cancel() }}
        onPhoto={sendPhoto} photoBusy={photoBusy} photoWanted={!!photoMissing} onReadAloud={readAloud}
        askingField={conv.status === 'draft' ? conv.intake_state?.asked : null} />
      <InspectorDrawer caseId={conv.id} />
      {letterOpen && <LetterSheet caseId={letterCase ?? conv.id} lang={lang} onClose={closeLetter} />}
    </div>
  )
}

function Bubble({ m, lang, isLast, busy, conv, onChoice, onFile, onWhatsApp, onLetter, onLetterCase, onOpenCase, onSpeak }:
  { m: Message; lang: Lang; isLast: boolean; busy: boolean; conv: Conversation; onChoice: (c: Choice) => void
    onFile: () => void; onWhatsApp: () => void; onLetter: () => void; onLetterCase: (id: string) => void; onOpenCase: (id: string) => void; onSpeak: () => void }) {
  if (m.sender === 'user') {
    return <div className="bubble max-w-[85%] self-end rounded-[20px_20px_4px_20px] bg-stamp px-4 py-2.5 text-[18px] text-white">{m.content}</div>
  }
  const o = m.options || {}
  const choices = isLast && !busy ? (o.choices ?? []) : []
  const actions = isLast && !busy && ['draft', 'awaiting_consent'].includes(conv.status) ? (o.actions ?? []) : []
  const feedback = choices.filter((c) => c.kind === 'feedback')
  const isStatus = m.message_type === 'status_update'
  return (
    <div className={`bubble flex max-w-[95%] flex-col gap-2 self-start ${isStatus ? 'rounded-2xl border-l-4 border-stamp bg-sheet p-4' : ''}`}>
      <div className="flex items-start gap-2">
        <p className="whitespace-pre-line text-[19px] leading-snug">{m.content}</p>
        <button onClick={onSpeak} aria-label={t(lang, 'ws.read_aloud')} className="mt-0.5 grid h-10 w-10 flex-none place-items-center rounded-full bg-paper-deep text-stamp">
          <SpeakerIcon size={20} />
        </button>
      </div>

      {m.message_type === 'rag_answer' && (o.can_answer ? (
        <div className="rounded-2xl bg-sheet p-3 ring-1 ring-rule">
          <div className="text-xs font-bold uppercase tracking-wide text-leaf">⚖️ {t(lang, 'ws.sources')}</div>
          {m.citations.map((c, i) => (
            <div key={i} className="mt-2 text-[15px]">
              <div className="font-bold">{c.section_ref} · {c.doc_title}</div>
              <blockquote className="my-1 border-l-4 border-leaf pl-2 font-[var(--font-letter)] italic">“{c.verbatim_quote}”</blockquote>
              <div className="text-xs text-ink-soft">✓ verbatim · verified {c.verified_at} · <a className="underline" href={c.source_url} target="_blank" rel="noreferrer">source</a></div>
            </div>
          ))}
        </div>
      ) : <div className="text-sm text-ink-soft">🛑 {t(lang, 'ws.refused')}</div>)}

      {o.flags && o.flags.some((f: string) => !f.startsWith('Citizen reports')) && (
        <div className="rounded-2xl bg-sheet p-3 ring-1 ring-rule">
          <div className="text-xs font-bold uppercase tracking-wide text-ink-soft">{t(lang, 'ws.flags')}</div>
          <ul className="mt-1 list-disc pl-5 text-[15px]">{o.flags.filter((f: string) => !f.startsWith('Citizen reports')).map((f: string, i: number) => <li key={i}>{f}</li>)}</ul>
        </div>
      )}

      {choices.length > 0 && feedback.length === 0 && (
        <div className="flex flex-wrap gap-2">
          {choices.map((c) => (
            <button key={c.kind + c.value} className={c.kind === 'skip' ? 'chip !border-rule !text-ink-soft' : 'chip'} onClick={() => onChoice(c)}>{c.label}</button>
          ))}
        </div>
      )}
      {feedback.length > 0 && conv.status === 'resolved' && (
        <div className="grid grid-cols-2 gap-3">
          {feedback.map((c) => (
            <button key={c.value} onClick={() => onChoice(c)}
              className={`min-h-16 rounded-2xl text-xl font-extrabold text-white ${c.value === 'accept' ? 'bg-leaf' : 'bg-danger'}`}>
              {c.value === 'accept' ? '✓' : '✕'} {c.label}
            </button>
          ))}
        </div>
      )}
      {(o.letter_case || o.open_case) && actions.length === 0 && (
        <div className="flex flex-wrap gap-2" data-testid="followup-actions">
          {o.letter_case && <button onClick={() => onLetterCase(o.letter_case!)} data-testid="followup-letter" className="min-h-12 rounded-2xl border-2 border-stamp bg-sheet px-4 font-extrabold text-stamp">📄 {t(lang, 'letter.view')}</button>}
          {o.open_case && o.open_case !== conv.id && <button onClick={() => onOpenCase(o.open_case!)} data-testid="followup-open" className="min-h-12 rounded-2xl bg-stamp px-4 font-extrabold text-white">💬 {t(lang, 'g.open_chat')}</button>}
        </div>
      )}
      {actions.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2">
          <button onClick={onLetter} data-testid="view-letter" className="min-h-16 rounded-2xl border-2 border-stamp bg-sheet text-xl font-extrabold text-stamp sm:col-span-2">📄 {t(lang, 'letter.view')}</button>
          {actions.includes('whatsapp') && <button onClick={onWhatsApp} className="min-h-16 rounded-2xl bg-[#1E9E5A] text-xl font-extrabold text-white">🟢 {t(lang, 'ws.whatsapp')}</button>}
          {actions.includes('file') && <button onClick={onFile} disabled={o.claim_check_passed === false} className="min-h-16 rounded-2xl bg-stamp text-xl font-extrabold text-white disabled:opacity-40">📮 {t(lang, 'ws.file')}</button>}
        </div>
      )}
    </div>
  )
}
