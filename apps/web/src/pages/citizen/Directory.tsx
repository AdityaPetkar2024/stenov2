import { useEffect, useMemo, useState } from 'react'
import CitizenShell from '../../components/CitizenShell'
import { api, type Directory as Dir } from '../../lib/api'
import { t } from '../../lib/i18n'
import { useLang } from '../../lib/lang'
import { ErrorBox, Loading } from './common'

export default function Directory() {
  const [lang] = useLang()
  const [d, setD] = useState<Dir | null>(null)
  const [err, setErr] = useState(false)
  const [q, setQ] = useState('')
  useEffect(() => { api.directory().then(setD).catch(() => setErr(true)) }, [])
  const needle = q.trim().toLowerCase()
  const bescom = useMemo(() => (d?.bescom ?? []).filter((u) => !needle ||
    [u.unit, u.subdivision, u.division, u.circle, u.station ?? '', ...u.areas].join(' ').toLowerCase().includes(needle)), [d, needle])
  const food = useMemo(() => (d?.food ?? []).filter((o) => !needle || `${o.title} ${o.address}`.toLowerCase().includes(needle)), [d, needle])
  const khata = useMemo(() => (d?.khata ?? []).filter((a) => !needle || `${a.aro} ${a.zone} ${a.wards.join(' ')}`.toLowerCase().includes(needle)), [d, needle])

  return (
    <CitizenShell title={t(lang, 'nav.directory')}>
      <p className="mt-1 text-ink-soft">{t(lang, 'dir.note')}</p>
      {err && <ErrorBox lang={lang} />}
      {!err && !d && <Loading lang={lang} />}
      {d && <>
        <h2 className="mt-5 text-lg font-extrabold">{t(lang, 'dir.helplines')}</h2>
        <div className="mt-2 grid gap-3 sm:grid-cols-2">
          {d.helplines.map((h) => (
            <a key={h.phone} href={`tel:${h.phone}`} className="flex items-center gap-3 rounded-2xl bg-stamp p-4 text-white" data-testid="helpline">
              <span className="text-3xl" aria-hidden>{h.department === 'electricity' ? '⚡' : h.department === 'khata' ? '🏠' : '🌾'}</span>
              <span className="flex-1"><span className="block font-bold">{t(lang, `g.dept_${h.department}`)}</span><span className="text-2xl font-extrabold">{h.phone}</span></span>
              <span className="rounded-xl bg-white/20 px-3 py-1 font-bold">📞 {t(lang, 'dir.call')}</span>
            </a>
          ))}
        </div>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t(lang, 'dir.search')} aria-label={t(lang, 'dir.search')}
          className="mt-5 min-h-12 w-full rounded-2xl border-2 border-rule bg-sheet px-4 text-lg" data-testid="dir-search" />
        {bescom.length + food.length + khata.length === 0 && <p className="mt-4 text-ink-soft" data-testid="dir-none">{t(lang, 'dir.none')}</p>}
        {bescom.length > 0 && <>
          <h2 className="mt-5 text-lg font-extrabold">{t(lang, 'dir.bescom')} ({bescom.length})</h2>
          <ul className="mt-2 grid gap-2 sm:grid-cols-2">{bescom.slice(0, 60).map((u) => (
            <li key={`${u.unit}-${u.subdivision}`} className="rounded-xl border border-rule bg-sheet p-3" data-testid="office">
              <div className="font-bold">{u.unit}</div>
              <div className="text-sm text-ink-soft">{u.subdivision} · {u.division} · {u.circle}</div>
              {u.areas.length > 0 && <div className="mt-1 text-sm"><b>{t(lang, 'dir.areas')}:</b> {u.areas.slice(0, 8).join(', ')}{u.areas.length > 8 ? '…' : ''}</div>}
              {u.source_url && <a href={u.source_url} target="_blank" rel="noreferrer" className="mt-1 inline-block text-sm font-semibold text-stamp underline">{t(lang, 'dir.source')}</a>}
            </li>))}</ul>
        </>}
        {food.length > 0 && <>
          <h2 className="mt-5 text-lg font-extrabold">{t(lang, 'dir.food')} ({food.length})</h2>
          <ul className="mt-2 grid gap-2 sm:grid-cols-2">{food.slice(0, 60).map((o) => (
            <li key={o.title} className="rounded-xl border border-rule bg-sheet p-3" data-testid="office">
              <div className="font-bold">{o.title}</div>
              <div className="text-sm text-ink-soft">{o.address}</div>
              {o.phone && <a href={`tel:${o.phone.replace(/[^\d+]/g, '')}`} className="mt-1 inline-block font-semibold text-stamp">📞 {o.phone}</a>}
              {o.source_url && <a href={o.source_url} target="_blank" rel="noreferrer" className="ml-3 text-sm font-semibold text-stamp underline">{t(lang, 'dir.source')}</a>}
            </li>))}</ul>
        </>}
        {khata.length > 0 && <>
          <h2 className="mt-5 text-lg font-extrabold">{t(lang, 'dir.khata')} ({khata.length})</h2>
          <ul className="mt-2 grid gap-2 sm:grid-cols-2">{khata.slice(0, 64).map((a) => (
            <li key={`${a.zone}-${a.aro}`} className="rounded-xl border border-rule bg-sheet p-3" data-testid="office">
              <div className="font-bold">ARO {a.aro}</div>
              <div className="text-sm text-ink-soft">{a.zone} Zone · GBA / BBMP</div>
              {a.wards.length > 0 && <div className="mt-1 text-sm"><b>{t(lang, 'dir.areas')}:</b> {a.wards.join(', ')}</div>}
              {a.source_url && <a href={a.source_url} target="_blank" rel="noreferrer" className="mt-1 inline-block text-sm font-semibold text-stamp underline">{t(lang, 'dir.source')}</a>}
            </li>))}</ul>
        </>}
      </>}
    </CitizenShell>
  )
}
