import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { api, type Lang, type Notice2 } from '../lib/api'
import { t } from '../lib/i18n'
import ShareBar from './ShareBar'

/** The stored resolution notice: what the department recorded and the message sent to the citizen. */
export default function NoticeSheet({ docId, lang, onClose }: { docId: string; lang: Lang; onClose: () => void }) {
  const [n, setN] = useState<Notice2 | null>(null)
  const [docLang, setDocLang] = useState<Lang>('en')
  useEffect(() => { api.readDocument(docId).then((d) => { setN(d.content as Notice2); setDocLang(d.language) }).catch(() => {}) }, [docId])
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', esc); return () => window.removeEventListener('keydown', esc)
  }, [onClose])
  const lab = n?.labels ?? {}
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-ink/55 p-3 sm:p-6" role="dialog" aria-modal="true" aria-label={t(lang, 'docs.resolution_notice')}>
      <div className="w-full max-w-2xl">
        <div className="sticky top-0 z-10 mb-3 rounded-2xl bg-sheet p-2 shadow-lg">
          <div className="flex items-center gap-2"><h2 className="flex-1 px-2 text-lg font-extrabold text-stamp">{t(lang, 'docs.resolution_notice')}</h2>
            <button onClick={onClose} className="min-h-11 rounded-xl bg-paper-deep px-4 font-bold text-ink-soft">✕ {t(lang, 'letter.close')}</button></div>
          <ShareBar lang={lang} docId={docId} title={`${lab.heading ?? ''} ${n?.docket_number ?? ''}`.trim()} filed />
        </div>
        {n && (
          <article className="rounded-md bg-sheet px-6 py-8 text-[16px] leading-relaxed shadow-xl sm:px-10" lang={docLang} data-testid="notice-paper">
            <h3 className="text-2xl font-extrabold text-stamp">{lab.heading}</h3>
            <p className="font-bold">{n.complaint}</p>
            <dl className="mt-3 text-[15px]">
              {n.docket_number && <div><dt className="inline text-ink-soft">{lab.docket}: </dt><dd className="inline font-mono font-bold">{n.docket_number}</dd></div>}
              {n.officer && <div><dt className="inline text-ink-soft">{lab.officer}: </dt><dd className="inline">{n.officer}</dd></div>}
              {n.date && <div><dt className="inline text-ink-soft">{lab.date}: </dt><dd className="inline">{n.date.slice(0, 10)}</dd></div>}
            </dl>
            {n.message && <section className="mt-4 rounded-xl bg-paper p-3"><h4 className="font-bold">{lab.message}</h4><p className="whitespace-pre-line">{n.message}</p></section>}
            {n.form.length > 0 && <section className="mt-4"><h4 className="font-bold">{lab.recorded}{lab.form_lang ? ` (${lab.form_lang})` : ''}</h4>
              <ul className="mt-1 space-y-1" lang="en">{n.form.map((r) => <li key={r.label}><span className="text-ink-soft">{r.label}:</span> {r.value}</li>)}</ul></section>}
            {n.note && <section className="mt-4"><h4 className="font-bold">{lab.note}</h4><p lang="en">{n.note}</p></section>}
            {n.next_forum && <section className="mt-4"><h4 className="font-bold">{lab.next}</h4><p>{n.next_forum}</p></section>}
          </article>
        )}
      </div>
    </div>,
    document.body,
  )
}
