import { useEffect, useState } from 'react'
import CitizenShell from '../../components/CitizenShell'
import LetterSheet from '../../components/LetterSheet'
import NoticeSheet from '../../components/NoticeSheet'
import { api, type DocMeta, type Grievance } from '../../lib/api'
import { LANGS, t } from '../../lib/i18n'
import { useLang } from '../../lib/lang'
import { Empty, ErrorBox, Loading } from './common'
import { fmt } from './format'

/** Every stored document (complaint letters and resolution notices), grouped by complaint, newest first. */
export default function Documents() {
  const [lang] = useLang()
  const [docs, setDocs] = useState<DocMeta[] | null>(null)
  const [cases, setCases] = useState<Record<string, Grievance>>({})
  const [err, setErr] = useState(false)
  const [open, setOpen] = useState<DocMeta | null>(null)
  useEffect(() => {
    Promise.all([api.myDocuments(), api.myGrievances()]).then(([d, g]) => {
      setDocs(d); setCases(Object.fromEntries(g.map((x) => [x.id, x])))
    }).catch(() => setErr(true))
  }, [])
  const byCase: [string, DocMeta[]][] = []
  for (const d of docs ?? []) {
    const hit = byCase.find(([id]) => id === d.case_id)
    if (hit) hit[1].push(d); else byCase.push([d.case_id, [d]])
  }
  return (
    <CitizenShell title={t(lang, 'nav.documents')}>
      <p className="mt-1 text-ink-soft">{t(lang, 'docs.intro')}</p>
      {err && <ErrorBox lang={lang} />}
      {!err && !docs && <Loading lang={lang} />}
      {docs && docs.length === 0 && <Empty icon="📄" text={t(lang, 'docs.empty')} />}
      {byCase.map(([cid, list]) => {
        const g = cases[cid]
        return (
          <section key={cid} className="mt-5" data-testid="doc-group">
            <h2 className="text-lg font-extrabold">{g ? (g.card_label?.[lang] || g.card_label?.en || g.title) : cid.slice(0, 8)}
              <span className="ml-2 font-mono text-base text-ink-soft">{list[0].docket_number}</span></h2>
            <ul className="mt-2 grid gap-2 sm:grid-cols-2">
              {list.map((d) => (
                <li key={d.id}>
                  <button onClick={() => setOpen(d)} className="w-full rounded-2xl border border-rule bg-sheet p-4 text-left shadow-sm hover:border-stamp" data-testid="document" data-type={d.doc_type} data-lang={d.language}>
                    <div className="flex items-start gap-3">
                      <span className="text-3xl" aria-hidden>{d.doc_type === 'complaint_letter' ? '📄' : '✅'}</span>
                      <div className="min-w-0 flex-1">
                        <div className="font-extrabold">{d.doc_type === 'complaint_letter' ? t(lang, 'docs.complaint_letter') : t(lang, 'docs.resolution_notice')}</div>
                        <div className="text-sm text-ink-soft">{LANGS.find((x) => x.code === d.language)?.label} · {t(lang, 'docs.version')} {d.version} · {fmt(lang, d.created_at, false)}</div>
                      </div>
                      {d.official && <span className="rounded-full bg-stamp/10 px-2 py-0.5 text-xs font-bold text-stamp">{t(lang, 'docs.official')}</span>}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )
      })}
      {open?.doc_type === 'complaint_letter' && <LetterSheet caseId={open.case_id} lang={lang} initialLang={open.language} onClose={() => setOpen(null)} />}
      {open?.doc_type === 'resolution_notice' && <NoticeSheet docId={open.id} lang={lang} onClose={() => setOpen(null)} />}
    </CitizenShell>
  )
}
