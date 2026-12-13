import { useEffect, useRef, useState } from 'react'
import type { Lang } from '../lib/api'
import { idProblem } from '../lib/idRules'
import { t } from '../lib/i18n'
import StampMic, { type MicState } from './StampMic'
import { onMicLevel, type VoiceState } from '../lib/voice'
import { CamIcon, SpeakerIcon } from './ui'

/** The dock: large mic, camera upload, text box, and Read Aloud. Big touch targets, one row. */
export default function VoiceAgentBar({ lang, voice, busy, onMic, onText, onPhoto, onReadAloud, reading, status, wide = false, photoBusy = false, photoWanted = false, handsFree = false, onHandsFree, askingField }:
  { lang: Lang; voice: VoiceState; busy: boolean; onMic: () => void; onText: (s: string) => void
    onPhoto: (f: File) => void; onReadAloud: () => void; reading: boolean; status?: string; wide?: boolean
    photoBusy?: boolean; photoWanted?: boolean; handsFree?: boolean; onHandsFree?: (v: boolean) => void; askingField?: string | null }) {
  const [text, setText] = useState('')
  const bad = text.trim().length >= 3 ? idProblem(askingField, text) : null
  const cam = useRef<HTMLInputElement>(null)
  const micState: MicState = voice === 'listening' ? 'listening' : voice === 'speaking' ? 'speaking' : (busy || voice === 'processing') ? 'busy' : 'idle'
  const send = () => { if (text.trim()) { onText(text.trim()); setText('') } }
  return (
    <footer className={`fixed inset-x-0 bottom-0 z-20 border-t border-rule bg-sheet px-3 pt-2 pb-[calc(10px+env(safe-area-inset-bottom))] ${wide ? '' : 'md:left-80'}`}>
      <div className="mx-auto flex max-w-2xl items-center gap-3">
        <div className="min-w-0 flex-1">
          <p className="flex items-center gap-2 truncate text-[15px] text-ink-soft" aria-live="polite" data-testid="voice-status" data-state={micState}>
            <span className={`voice-dot ${micState === 'busy' ? 'processing' : micState}`} aria-hidden="true" />
            <span className="font-bold text-ink">{t(lang, `ws.state_${micState === 'busy' ? 'processing' : micState}`)}</span>
            {micState === 'listening' && <MicLevel label={t(lang, 'ws.mic_level')} />}
            {onHandsFree && (
              <button type="button" onClick={() => onHandsFree(!handsFree)} aria-pressed={handsFree} data-testid="handsfree"
                className={`ml-auto flex-none rounded-full px-2.5 py-0.5 text-xs font-bold ${handsFree ? 'bg-leaf text-white' : 'bg-paper-deep text-ink-soft'}`}>
                {handsFree ? `🎙 ${t(lang, 'ws.handsfree_on')}` : t(lang, 'ws.handsfree_off')}
              </button>
            )}
            <span className="truncate">· {status ?? (micState === 'listening' ? t(lang, 'ws.voice_listening') : micState === 'busy' ? (voice === 'processing' ? t(lang, 'ws.voice_processing') : t(lang, 'ws.thinking')) : micState === 'speaking' ? t(lang, 'ws.voice_speaking') : t(lang, 'ws.tap_speak'))}</span>
          </p>
          <form className="mt-1 flex gap-2" onSubmit={(e) => { e.preventDefault(); send() }}>
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder={t(lang, 'ws.type_here')} aria-label={t(lang, 'ws.type_here')}
              className="min-h-12 w-full min-w-0 flex-1 rounded-full border-[1.5px] border-rule bg-paper px-4 text-[17px] outline-none focus:border-stamp-bright" />
            <button type="submit" aria-label={t(lang, 'ws.send')} className="grid h-12 w-12 flex-none place-items-center rounded-full bg-paper-deep text-stamp">
              <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path fill="currentColor" d="M3.4 20.4 21 12 3.4 3.6 3.4 10l12.6 2-12.6 2z" /></svg>
            </button>
          </form>
          {bad && <p className="mt-1 px-2 text-sm font-semibold text-danger" role="status" data-testid="id-hint">
            {t(lang, `ws.id_hint_${askingField}`).replace('{want}', bad.want).replace('{got}', String(bad.got))}</p>}
          <div className="mt-2 flex gap-2">
            <button type="button" onClick={() => cam.current?.click()} disabled={photoBusy} data-testid="photo-button"
              className={`flex min-h-14 items-center gap-2.5 whitespace-nowrap rounded-2xl px-4 text-lg font-bold disabled:opacity-60 ${photoWanted ? 'bg-marigold text-ink shadow-md ring-2 ring-marigold/50' : 'border-2 border-stamp text-stamp'}`}>
              <CamIcon size={32} /> {photoBusy ? t(lang, 'ws.reading_photo') : t(lang, 'ws.camera')}
            </button>
            <button type="button" onClick={onReadAloud} className={`flex min-h-14 items-center gap-2 whitespace-nowrap rounded-2xl px-3 font-semibold ${reading ? 'bg-marigold text-ink' : 'bg-stamp text-white'}`}>
              <SpeakerIcon size={22} /> {t(lang, 'ws.read_aloud')}
            </button>
            <input ref={cam} id="bill-photo-input" type="file" accept="image/*,application/pdf" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) onPhoto(f); e.target.value = '' }} />
          </div>
        </div>
        <StampMic onClick={onMic} state={micState} label={micState === 'speaking' ? t(lang, 'ws.voice_speaking') : micState === 'listening' ? t(lang, 'ws.voice_listening') : t(lang, 'ws.tap_speak')} />
      </div>
    </footer>
  )
}

/** Five bars that move with the live mic loudness, so the citizen can see the mic is hearing them. */
function MicLevel({ label }: { label: string }) {
  const [v, setV] = useState(0)
  useEffect(() => onMicLevel(setV), [])
  return (
    <span className="flex h-4 flex-none items-end gap-[2px]" role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={100}
      aria-valuenow={Math.round(v * 100)} data-testid="mic-level">
      {[0.1, 0.25, 0.45, 0.65, 0.85].map((th, i) => (
        <span key={i} className={`w-[3px] rounded-sm transition-[height] ${v > th ? 'bg-leaf' : 'bg-rule'}`} style={{ height: `${4 + i * 3}px` }} />
      ))}
    </span>
  )
}
