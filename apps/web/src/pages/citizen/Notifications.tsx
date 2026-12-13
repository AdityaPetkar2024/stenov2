import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import CitizenShell from '../../components/CitizenShell'
import { markNoticesSeen } from '../../lib/citizenNav'
import { api, type Notice } from '../../lib/api'
import { t } from '../../lib/i18n'
import { useLang } from '../../lib/lang'
import { Empty, ErrorBox, Loading, StatusPill } from './common'
import { fmt } from './format'

export default function Notifications() {
  const [lang] = useLang()
  const [list, setList] = useState<Notice[] | null>(null)
  const [err, setErr] = useState(false)
  useEffect(() => { api.myNotifications().then((l) => { setList(l); markNoticesSeen() }).catch(() => setErr(true)) }, [])
  return (
    <CitizenShell title={t(lang, 'nav.notifications')}>
      {err && <ErrorBox lang={lang} />}
      {!err && !list && <Loading lang={lang} />}
      {list && list.length === 0 && <Empty icon="🔔" text={t(lang, 'notif.empty')} />}
      <ul className="mt-4 space-y-3">
        {list?.map((n, i) => (
          <li key={i} className="rounded-2xl border border-rule bg-sheet p-4" data-testid="notice">
            <div className="flex flex-wrap items-center gap-2 text-sm text-ink-soft">
              <span className="font-mono font-bold text-ink">{n.docket_number || '—'}</span><span>· {fmt(lang, n.at)}</span>
              <span className="ml-auto"><StatusPill lang={lang} status={n.status} /></span>
            </div>
            <p className="mt-2 whitespace-pre-line text-[17px]">{n.text}</p>
            <Link to={`/app?case=${n.case_id}`} className="mt-2 inline-flex min-h-11 items-center font-bold text-stamp">💬 {t(lang, 'g.open_chat')} →</Link>
          </li>
        ))}
      </ul>
    </CitizenShell>
  )
}
