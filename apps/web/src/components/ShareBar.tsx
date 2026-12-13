import { useState } from 'react'
import { api, type Lang, type ShareMethod, type ShareOutcome } from '../lib/api'
import { t } from '../lib/i18n'

type State = 'idle' | 'working' | ShareOutcome | 'failed'

function save(file: File) {
  const url = URL.createObjectURL(file)
  const a = document.createElement('a')
  a.href = url; a.download = file.name; document.body.appendChild(a); a.click(); a.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 4000)
}

/** Download the stored PDF, or hand it to the phone's share menu (WhatsApp is one choice there).
 *  The status says only what the browser can know: a share menu reports a hand-over, never a delivery. */
export default function ShareBar({ lang, docId, title, filed }: { lang: Lang; docId: string | null; title: string; filed: boolean }) {
  const [state, setState] = useState<State>('idle')
  const record = (m: ShareMethod, o: ShareOutcome) => { if (docId) api.documentShared(docId, m, o).catch(() => {}) }

  async function download() {
    if (!docId) return
    setState('working')
    try { save(await api.documentPdf(docId)); setState('downloaded'); record('download', 'downloaded') } catch { setState('failed') }
  }
  async function share() {
    if (!docId) return
    setState('working')
    let file: File
    try { file = await api.documentPdf(docId) } catch { setState('failed'); return }
    if (navigator.canShare?.({ files: [file] })) {
      try {
        await navigator.share({ files: [file], title, text: title })
        setState('handed_over'); record('share_sheet', 'handed_over')
      } catch (e) {
        const o: ShareOutcome = (e as Error).name === 'AbortError' ? 'cancelled' : 'unsupported'
        setState(o); record('share_sheet', o)
      }
      return
    }
    // desktop browsers can't pass a file to WhatsApp: save it, then the citizen attaches it there
    save(file); setState('unsupported'); record('share_sheet', 'unsupported')
  }

  if (!filed) return <p className="mt-2 px-2 text-sm text-ink-soft" data-testid="share-not-filed">{t(lang, 'letter.not_filed')}</p>
  const msg: Partial<Record<State, string>> = {
    working: t(lang, 'letter.preparing'), downloaded: t(lang, 'letter.share_downloaded'), handed_over: t(lang, 'letter.share_handed'),
    cancelled: t(lang, 'letter.share_cancelled'), unsupported: t(lang, 'letter.share_unsupported'), failed: t(lang, 'letter.share_failed'),
  }
  return (
    <div className="mt-2 px-1">
      <div className="flex flex-wrap gap-2">
        <button onClick={download} disabled={state === 'working'} className="min-h-11 rounded-xl bg-stamp px-4 font-bold text-white disabled:opacity-50" data-testid="pdf-download">⬇ {t(lang, 'letter.pdf')}</button>
        <button onClick={share} disabled={state === 'working'} className="min-h-11 rounded-xl bg-[#1E9E5A] px-4 font-bold text-white disabled:opacity-50" data-testid="pdf-share">📤 {t(lang, 'letter.share')}</button>
        {state === 'unsupported' && <a href={`https://wa.me/?text=${encodeURIComponent(title)}`} target="_blank" rel="noreferrer"
          className="flex min-h-11 items-center rounded-xl border-2 border-[#1E9E5A] px-3 font-bold text-[#1E7F4F]" data-testid="open-whatsapp">🟢 {t(lang, 'letter.open_whatsapp')}</a>}
      </div>
      {msg[state] && <p className={`mt-2 px-1 text-sm font-semibold ${state === 'failed' ? 'text-danger' : 'text-ink'}`} role="status" data-testid="share-status" data-state={state}>{msg[state]}</p>}
    </div>
  )
}
