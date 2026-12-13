import { speakable } from './speechText'
import { audioUrl, type Lang } from './api'

/**
 * One voice controller for the whole app.
 *
 * - Only one clip ever plays: a new speak() stops the previous clip and any device speech first,
 *   so React re-renders (or StrictMode double effects) can never overlap two copies of a reply,
 *   which is what produced the "2-second echo".
 * - Half duplex: the mic and the speaker are never on together. Starting to listen stops playback;
 *   speak() while listening is dropped.
 * - The mic asks the browser for echo cancellation, noise suppression and auto gain.
 * - Components subscribe to a single state: idle | listening | processing | speaking.
 */

export type VoiceState = 'idle' | 'listening' | 'processing' | 'speaking'
const BCP: Record<Lang, string> = { kn: 'kn-IN', hi: 'hi-IN', en: 'en-IN' }

let state: VoiceState = 'idle'
const subs = new Set<(s: VoiceState) => void>()
function setState(s: VoiceState) {
  if (s === state) return
  state = s
  subs.forEach((f) => f(s))
}
export const getVoiceState = () => state
export function onVoiceState(f: (s: VoiceState) => void) { subs.add(f); return () => { subs.delete(f) } }

// a single <audio> element, reused for every clip
let player: HTMLAudioElement | null = null
let generation = 0 // bumps on every stop; a stale clip or queue sees a different number and quits
let finish: (() => void) | null = null
let listening: Listener | null = null

function el() {
  if (!player) { player = new Audio(); player.preload = 'auto' }
  return player
}

/** Stop whatever is playing (Sarvam clip or device voice). Safe to call any time. */
export function stopSpeaking() {
  generation++
  if (player) { player.onended = null; player.onerror = null; player.pause(); player.removeAttribute('src'); player.load() }
  if ('speechSynthesis' in window) window.speechSynthesis.cancel()
  const f = finish; finish = null; f?.()
  if (state === 'speaking') setState('idle')
}

/** Speak one reply: the server's Bulbul audio when there is one, otherwise the device voice. */
export function speak(text: string, lang: Lang, url?: string | null): Promise<void> {
  if (listening) return Promise.resolve() // half duplex: never talk over the citizen
  stopSpeaking()
  const my = generation
  return playOne(text, lang, url, my)
}

/** Speak several replies in order. A later speak/speakAll/listen cancels the rest of the queue. */
export async function speakAll(items: { text: string; url?: string | null }[], lang: Lang) {
  if (listening || items.length === 0) return
  stopSpeaking()
  const my = generation
  for (const it of items) {
    if (my !== generation) return
    await playOne(it.text, lang, it.url, my)
  }
}

function playOne(text: string, lang: Lang, url: string | null | undefined, my: number): Promise<void> {
  return new Promise((resolve) => {
    if (my !== generation) return resolve()
    const done = () => { if (finish === done) finish = null; if (my === generation) setState('idle'); resolve() }
    finish = done
    setState('speaking')
    const u = audioUrl(url)
    if (!u) { deviceSpeak(text, lang, my).then(done); return }
    const a = el()
    a.onended = done
    a.onerror = () => { if (my === generation) deviceSpeak(text, lang, my).then(done); else done() }
    a.src = u
    a.play().catch(() => { if (my === generation) deviceSpeak(text, lang, my).then(done); else done() })
  })
}

function deviceSpeak(text: string, lang: Lang, my: number): Promise<void> {
  return new Promise((resolve) => {
    if (!('speechSynthesis' in window) || my !== generation) return resolve()
    window.speechSynthesis.cancel()
    const ut = new SpeechSynthesisUtterance(speakable(text, lang))
    ut.lang = BCP[lang]
    ut.rate = lang === 'en' ? 1 : 0.95
    const v = window.speechSynthesis.getVoices().find((x) => x.lang === BCP[lang])
    if (v) ut.voice = v
    ut.onend = () => resolve()
    ut.onerror = () => resolve()
    window.speechSynthesis.speak(ut)
  })
}

export type Listener = { stop: () => void; cancel: () => void }

export const MIC_CONSTRAINTS: MediaStreamConstraints = {
  audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
}

function pickMime() {
  const opts = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']
  return opts.find((m) => typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported?.(m)) || ''
}

/**
 * Record one utterance. Stops any playback first (half duplex).
 * mode 'server': MediaRecorder -> blob for Sarvam STT (auto-stops after 25 s, or after ~1.6 s of silence once speech started).
 * mode 'browser': the browser's own SpeechRecognition.
 * The caller gets exactly one onResult (unless cancelled) and exactly one onEnd.
 */
export function listen(lang: Lang, mode: 'server' | 'browser', onResult: (r: { text?: string; blob?: Blob }) => void,
                       onEnd: () => void, onError?: (kind: 'denied' | 'error') => void, opts: { auto?: boolean } = {}): Listener {
  stopSpeaking()
  if (mode === 'server' && serverSttDown && browserSTT()) mode = 'browser'  // Sarvam STT failed earlier: use the browser's
  listening?.cancel()
  let ended = false
  let cancelled = false
  const end = () => {
    if (ended) return
    ended = true
    if (listening === me) listening = null
    if (state === 'listening') setState('idle')
    onEnd()
  }
  const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
  let me: Listener
  setState('listening')

  if (mode === 'browser' && SR) {
    const rec = new SR()
    rec.lang = BCP[lang]
    rec.interimResults = false
    rec.maxAlternatives = 1
    rec.onresult = (e: any) => { if (!cancelled) onResult({ text: e.results[0][0].transcript }) }
    rec.onend = end
    rec.onerror = (e: any) => {
      const k = e?.error
      if (k !== 'no-speech' && k !== 'aborted') onError?.(k === 'not-allowed' || k === 'service-not-allowed' ? 'denied' : 'error')
      end()
    }
    try { rec.start() } catch { end() }
    me = { stop: () => { try { rec.stop() } catch { end() } }, cancel: () => { cancelled = true; try { rec.abort() } catch { /* */ } end() } }
    listening = me
    return me
  }

  let rec: MediaRecorder | null = null
  let stream: MediaStream | null = null
  let ctx: AudioContext | null = null
  let timer = 0
  const chunks: BlobPart[] = []
  const release = () => {
    window.clearTimeout(timer)
    stream?.getTracks().forEach((tr) => tr.stop())
    ctx?.close().catch(() => {})
    ctx = null
  }
  navigator.mediaDevices.getUserMedia(MIC_CONSTRAINTS).then((s) => {
    stream = s
    if (cancelled || ended) { release(); return }
    const mime = pickMime()
    rec = mime ? new MediaRecorder(s, { mimeType: mime }) : new MediaRecorder(s)
    rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data) }
    rec.onstop = () => {
      release()
      if (!cancelled && chunks.length) onResult({ blob: new Blob(chunks, { type: rec?.mimeType || 'audio/webm' }) })
      end()
    }
    rec.start(250)
    timer = window.setTimeout(() => rec?.state === 'recording' && rec.stop(), 25000)
    // a tap always sends what was recorded; only an automatic (hands-free) listen gives up when nobody speaks
    watchSilence(s, () => rec?.state === 'recording' && rec.stop(),
      opts.auto ? () => { cancelled = true; if (rec?.state === 'recording') rec.stop() } : undefined).then((c) => { ctx = c })
  }).catch((e) => { release(); onError?.(e?.name === 'NotAllowedError' || e?.name === 'SecurityError' ? 'denied' : 'error'); end() })
  me = {
    stop: () => { if (rec?.state === 'recording') rec.stop(); else if (!rec) { cancelled = true; release(); end() } },
    cancel: () => { cancelled = true; if (rec?.state === 'recording') rec.stop(); else { release(); end() } },
  }
  listening = me
  return me
}

/** Live mic loudness 0..1 while listening, for the level meter (proof the mic is taking input). */
const levelSubs = new Set<(v: number) => void>()
export const onMicLevel = (fn: (v: number) => void) => { levelSubs.add(fn); return () => { levelSubs.delete(fn) } }
const emitLevel = (v: number) => levelSubs.forEach((fn) => fn(v))

/** Sarvam STT failed (no key, network, quota): switch to the browser's own recognition for this session. */
let serverSttDown = false
export const markServerSttDown = () => { serverSttDown = true }

/**
 * Ends the recording after a pause, once the citizen has said something.
 * The speech threshold adapts to the room: it is measured against the mic's own noise floor, because laptop mics
 * with noise suppression often peak far below a fixed level (that made v14 discard real speech as "silence").
 */
async function watchSilence(stream: MediaStream, onSilence: () => void, onNoSpeech?: () => void): Promise<AudioContext | null> {
  const AC = window.AudioContext || (window as any).webkitAudioContext
  if (!AC) return null
  const ctx: AudioContext = new AC()
  try { await ctx.resume() } catch { /* still try */ }
  const src = ctx.createMediaStreamSource(stream)
  const an = ctx.createAnalyser()
  an.fftSize = 1024
  src.connect(an)
  const buf = new Uint8Array(an.fftSize)
  let spoke = false
  let quietSince = 0
  let floor = 0.004
  let smooth = 0
  const started = performance.now()
  // setInterval, not requestAnimationFrame: rAF stops when the tab is in the background
  const iv = window.setInterval(() => {
    if (ctx.state === 'closed') { window.clearInterval(iv); emitLevel(0); return }
    an.getByteTimeDomainData(buf)
    let sum = 0
    for (let i = 0; i < buf.length; i++) { const v = (buf[i] - 128) / 128; sum += v * v }
    const rms = Math.sqrt(sum / buf.length)
    smooth = smooth * 0.6 + rms * 0.4
    const now = performance.now()
    if (now - started < 350) floor = Math.max(floor, smooth)           // first moments: learn the room
    else if (!spoke) floor = floor * 0.98 + Math.min(smooth, floor * 1.5) * 0.02
    const speakAt = Math.max(0.01, floor * 2.6)
    emitLevel(Math.min(1, smooth / Math.max(speakAt * 2.5, 0.02)))
    if (!spoke && onNoSpeech && now - started > 9000) { window.clearInterval(iv); emitLevel(0); onNoSpeech(); return }
    if (smooth > speakAt) { spoke = true; quietSince = 0 } else if (spoke) {
      if (!quietSince) quietSince = now
      if (now - quietSince > 1500 && now - started > 1200) { window.clearInterval(iv); emitLevel(0); onSilence(); return }
    }
  }, 50)
  return ctx
}

/** Mark the time between "recording finished" and "reply arrived". */
export const setProcessing = (on: boolean) => {
  if (on) { if (state !== 'listening') setState('processing') } else if (state === 'processing') setState('idle')
}

export const browserSTT = () => !!((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition)
