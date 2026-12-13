import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import CitizenShell from '../../components/CitizenShell'
import LetterSheet from '../../components/LetterSheet'
import { api, type Grievance } from '../../lib/api'
import { t } from '../../lib/i18n'
import { useLang } from '../../lib/lang'
import { Empty, ErrorBox, Loading, StatusPill } from './common'
import { fmt, who } from './format'

/** Status groups, in the order a citizen cares about: what needs them first. */
const GROUPS: [string, string[]][] = [
  ['grp.awaiting_info', ['awaiting_info']],
  ['grp.resolved', ['resolved']],
  ['grp.open', ['submitted', 'under_review', 'reopened', 'escalated']],
  ['grp.active', ['in_progress']],
  ['grp.drafting', ['draft', 'awaiting_consent', 'ready_to_submit']],
  ['grp.closed', ['closed']],
  ['grp.rejected', ['rejected']],
]
const HAS_LETTER = new Set(['ready_to_submit', 'submitted', 'under_review', 'in_progress', 'awaiting_info', 'resolved', 'closed', 'rejected', 'reopened', 'escalated'])

export default function Grievances() {
  const [lang] = useLang()
  const [list, setList] = useState<Grievance[] | null>(null)
  const [err, setErr] = useState(false)
  const [letter, setLetter] = useState<string | null>(null)
  useEffect(() => { api.myGrievances().then(setList).catch(() => setErr(true)) }, [])

  return (
    <CitizenShell title={t(lang, 'nav.grievances')}>
      {err && <ErrorBox lang={lang} />}
      {!err && !list && <Loading lang={lang} />}
      {list && list.length === 0 && <Empty icon="🗂" text={t(lang, 'g.empty')} />}
      {list && GROUPS.map(([key, statuses]) => {
        const items = list.filter((g) => statuses.includes(g.status))
        if (!items.length) return null
        return (
          <section key={key} className="mt-6" data-testid={`group-${statuses[0]}`}>
            <h2 className="text-lg font-extrabold text-ink-soft">{t(lang, key)} <span className="text-base">({items.length})</span></h2>
            <div className="mt-2 space-y-3">{items.map((g) => <Card key={g.id} g={g} onLetter={() => setLetter(g.id)} />)}</div>
          </section>
        )
      })}
      {letter && <LetterSheet caseId={letter} lang={lang} onClose={() => setLetter(null)} />}
    </CitizenShell>
  )
}

function Card({ g, onLetter }: { g: Grievance; onLetter: () => void }) {
  const [lang] = useLang()
  const [open, setOpen] = useState(false)
  const label = g.card_label?.[lang] || g.card_label?.en || g.title
  const next = g.escalation_route?.[0]
  return (
    <article className="rounded-2xl border border-rule bg-sheet p-4 shadow-sm" data-testid="grievance" data-id={g.id}>
      <div className="flex flex-wrap items-start gap-2">
        <div className="min-w-0 flex-1">
          <div className="text-sm font-semibold text-ink-soft">{t(lang, `g.dept_${g.department}`)}</div>
          <h3 className="text-xl font-extrabold leading-tight">{label}</h3>
        </div>
        <StatusPill lang={lang} status={g.status} />
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-[15px] sm:grid-cols-4">
        <div><dt className="text-ink-soft">{t(lang, 'g.docket')}</dt><dd className="font-mono font-bold" data-testid="docket">{g.docket_number || '—'}</dd></div>
        <div><dt className="text-ink-soft">{t(lang, 'g.filed')}</dt><dd className="font-semibold">{fmt(lang, g.filed_at, false)}</dd></div>
        <div><dt className="text-ink-soft">{t(lang, 'g.updated')}</dt><dd className="font-semibold">{fmt(lang, g.updated_at)}</dd></div>
        <div><dt className="text-ink-soft">{t(lang, 'g.assigned')}</dt><dd className="font-semibold">{g.assigned_to || '—'}</dd></div>
      </dl>
      {g.latest_update && (
        <div className="mt-3 rounded-xl bg-paper p-3" data-testid="latest-update">
          <div className="text-sm font-semibold text-ink-soft">{t(lang, 'g.latest')} · {fmt(lang, g.latest_update.at)}</div>
          <p className="mt-1 whitespace-pre-line">{g.latest_update.text}</p>
        </div>
      )}
      {next && ['resolved', 'reopened', 'rejected', 'escalated'].includes(g.status) && (
        <p className="mt-2 text-[15px] text-ink-soft">{t(lang, 'g.escalation')}: <b className="text-ink">{next.forum}</b></p>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <Link to={`/app?case=${g.id}`} className="flex min-h-11 items-center rounded-xl bg-stamp px-4 font-bold text-white" data-testid="open-chat">💬 {t(lang, 'g.open_chat')}</Link>
        {HAS_LETTER.has(g.status) && <button onClick={onLetter} className="min-h-11 rounded-xl border-2 border-stamp px-4 font-bold text-stamp" data-testid="view-letter">📄 {t(lang, 'g.view_letter')}</button>}
        {g.history.length > 0 && <button onClick={() => setOpen(!open)} aria-expanded={open} className="min-h-11 rounded-xl px-3 font-semibold text-ink-soft hover:bg-paper" data-testid="toggle-timeline">
          🕒 {t(lang, 'g.timeline')} ({g.history.length})</button>}
      </div>
      {open && (
        <ol className="mt-3 border-l-2 border-rule pl-4" data-testid="timeline">
          {g.history.map((h, i) => (
            <li key={i} className="relative pb-3">
              <span className="absolute -left-[23px] top-1.5 h-3 w-3 rounded-full bg-stamp" aria-hidden />
              <div className="flex flex-wrap items-center gap-2"><StatusPill lang={lang} status={h.to} />
                <span className="text-sm text-ink-soft">{fmt(lang, h.at)} · {who(lang, h.by)}</span></div>
              {h.note && <p className="mt-1 text-[15px]">{h.note}</p>}
            </li>
          ))}
        </ol>
      )}
    </article>
  )
}
