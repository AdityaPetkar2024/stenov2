import { useEffect, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { api, type Lang, type LetterResponse } from '../lib/api'
import { LANGS, t } from '../lib/i18n'
import { speak, stopSpeaking } from '../lib/voice'
import ShareBar from './ShareBar'
import { SpeakerIcon } from './ui'

const EN_LABELS = { from: 'From', to: 'To', date: 'Date', ref: 'Ref', subject: 'Subject', facts: 'Facts of the case',
  figures: 'Figures (confirmed by me and checked by Steno)', narrative: 'In my own words', relief: 'Relief requested',
  enclosures: 'Enclosures', declaration: 'Declaration', ipgrs: 'IPGRS category', signature: '(Signature)', official_source: 'office from the official list' }

/** The formal complaint letter: the English official copy and the citizen's own-language copy, stored PDF, share. */
export default function LetterSheet({ caseId, lang, onClose, initialLang }: { caseId: string; lang: Lang; onClose: () => void; initialLang?: Lang }) {
  const [view, setView] = useState<Lang>(initialLang ?? lang)
  const [data, setData] = useState<LetterResponse | null>(null)
  const [err, setErr] = useState('')
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    let live = true
    api.letter(caseId, view).then((d) => { if (!live) return; setData(d); setErr('') }).catch((e) => live && setErr((e as Error).message))
    return () => { live = false }
  }, [caseId, view])

  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', esc)
    document.body.classList.add('letter-open')
    return () => { window.removeEventListener('keydown', esc); document.body.classList.remove('letter-open'); stopSpeaking() }
  }, [onClose])

  async function copy() {
    if (!data) return
    try { await navigator.clipboard.writeText(data.text); setCopied(true); window.setTimeout(() => setCopied(false), 1800) } catch { /* clipboard blocked */ }
  }
  function readAloud() {
    if (!data) return
    const L = data.letter
    speak([L.subject, ...L.facts, ...L.prayer].join('. '), (L.language ?? 'en') as Lang)
  }

  const L = data?.letter
  const lab = { ...EN_LABELS, ...(L?.labels ?? {}) }
  const langs = data?.languages ?? [view]
  return createPortal(
    <div className="letter-modal fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-ink/55 p-3 sm:p-6" role="dialog" aria-modal="true" aria-label={t(lang, 'letter.title')}>
      <div className="w-full max-w-3xl">
        <div className="no-print sticky top-0 z-10 mb-3 rounded-2xl bg-sheet p-2 shadow-lg">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="flex-1 px-2 text-lg font-extrabold text-stamp">{t(lang, 'letter.title')}</h2>
            <button onClick={() => window.print()} disabled={!L} className="min-h-11 rounded-xl border-2 border-stamp px-3 font-bold text-stamp disabled:opacity-40" data-testid="letter-print">🖨 {t(lang, 'letter.print_only')}</button>
            <button onClick={copy} disabled={!L} className="min-h-11 rounded-xl border-2 border-stamp px-3 font-bold text-stamp">{copied ? `✓ ${t(lang, 'letter.copied')}` : t(lang, 'letter.copy')}</button>
            <button onClick={readAloud} disabled={!L} aria-label={t(lang, 'ws.read_aloud')} className="grid h-11 w-11 place-items-center rounded-xl bg-paper-deep text-stamp"><SpeakerIcon size={20} /></button>
            <button onClick={onClose} className="min-h-11 rounded-xl bg-paper-deep px-4 font-bold text-ink-soft">✕ {t(lang, 'letter.close')}</button>
          </div>
          {langs.length > 1 && (
            <div className="mt-2 flex flex-wrap gap-1 px-1" role="tablist" aria-label={t(lang, 'letter.language')} data-testid="letter-langs">
              {langs.map((l) => (
                <button key={l} role="tab" aria-selected={view === l} onClick={() => setView(l)} data-lang={l}
                  className={`min-h-10 rounded-full px-4 text-[15px] font-bold ${view === l ? 'bg-stamp text-white' : 'bg-paper-deep text-ink-soft'}`}>
                  {l === 'en' ? t(lang, 'letter.lang_official') : LANGS.find((x) => x.code === l)?.label}
                </button>
              ))}
            </div>
          )}
          <ShareBar lang={lang} docId={data?.document_id ?? null} title={L?.subject ?? ''} filed={!!data?.document_id} />
        </div>
        <p className="no-print mb-3 rounded-xl bg-marigold/25 px-3 py-2 text-[15px] text-ink" data-testid="letter-note">
          {view === 'en' ? t(lang, 'letter.official_note') : t(lang, 'letter.own_copy_note')}
          {L?.untranslated && L.untranslated.length > 0 && <> {t(lang, 'letter.untranslated')}</>}
        </p>
        {err && <p className="rounded-xl bg-sheet p-4 text-danger">{err}</p>}
        {!L && !err && (
          <div className="rounded-md bg-sheet p-8 shadow-xl" aria-busy="true">
            <p className="text-ink-soft">{t(lang, 'letter.loading')}</p>
            {[70, 40, 90, 85, 60, 95, 50].map((w, i) => <div key={i} className="skeleton mt-4 h-4" style={{ width: `${w}%` }} />)}
          </div>
        )}
        {L && (
          <article className="letter-paper rounded-md bg-sheet px-6 py-8 text-[16px] leading-relaxed text-ink shadow-xl sm:px-12 sm:py-12" lang={L.language ?? 'en'} data-testid="letter-paper">
            <div className="flex flex-wrap justify-between gap-6">
              <div><div className="text-xs font-bold uppercase tracking-wider text-ink-soft">{lab.from}</div>
                {L.from.map((x, i) => <div key={i} className={i === 0 ? 'font-bold' : ''}>{x}</div>)}</div>
              <div className="text-right"><div>{lab.date}: {L.date}</div>{L.ref && <div className="font-mono text-[14px]">{lab.ref}: {L.ref}</div>}</div>
            </div>
            <div className="mt-6"><div className="text-xs font-bold uppercase tracking-wider text-ink-soft">{lab.to}</div>
              {L.to.map((x, i) => <div key={i} className={i === 0 ? 'font-bold' : ''}>{x}</div>)}
              {L.to_source?.url && <div className="no-print mt-1 text-xs text-leaf">✓ {lab.official_source} · <a className="underline" href={L.to_source.url} target="_blank" rel="noreferrer">{t(lang, 'dir.source')}</a></div>}
            </div>
            <p className="mt-6"><span className="font-bold">{lab.subject}: </span><span className="font-bold underline decoration-rule underline-offset-4">{L.subject}</span></p>
            <p className="mt-5">{L.salutation}</p>
            <p className="mt-3">{L.intro}</p>
            {L.facts.length > 0 && <Section title={lab.facts}><ol className="list-decimal space-y-1 pl-6">{L.facts.map((f, i) => <li key={i}>{f}</li>)}</ol></Section>}
            {L.figures.length > 0 && <Section title={lab.figures}><ul className="list-disc space-y-1 pl-6">{L.figures.map((f, i) => <li key={i}>{f}</li>)}</ul></Section>}
            {L.narrative && <Section title={lab.narrative}><p>{L.narrative}</p></Section>}
            <Section title={lab.relief}>{L.prayer.map((p, i) => <p key={i} className={i ? 'mt-2' : ''}>{p}</p>)}</Section>
            {L.evidence.length > 0 && <Section title={lab.enclosures}><ol className="list-decimal space-y-1 pl-6">{L.evidence.map((f, i) => <li key={i}>{f}</li>)}</ol></Section>}
            <Section title={lab.declaration}><p>{L.declaration}</p></Section>
            <div className="mt-8">{L.signature.map((x, i) => <div key={i} className={x === '' ? 'h-8' : x === lab.signature ? 'text-ink-soft' : i === 3 ? 'font-bold' : ''}>{x}</div>)}</div>
            {L.ipgrs_category && <p className="mt-8 border-t border-rule pt-3 text-xs text-ink-soft">{lab.ipgrs}: {L.ipgrs_category}</p>}
            <p className="no-print mt-2 text-xs text-ink-soft">{data?.claim_check.passed ? `✓ ${t(lang, 'letter.figures_ok')}` : `⚠ ${t(lang, 'letter.figures_check')}`}</p>
          </article>
        )}
      </div>
    </div>,
    document.body,
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return <section className="mt-5"><h3 className="mb-1 font-bold">{title}:</h3>{children}</section>
}
