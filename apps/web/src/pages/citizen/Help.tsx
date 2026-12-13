import CitizenShell from '../../components/CitizenShell'
import { t } from '../../lib/i18n'
import { useLang } from '../../lib/lang'

export default function Help() {
  const [lang] = useLang()
  return (
    <CitizenShell title={t(lang, 'nav.help')}>
      <a href="tel:1912" className="mt-4 block rounded-2xl bg-danger p-4 text-lg font-bold text-white" data-testid="emergency">⚠️ {t(lang, 'help.emergency')}</a>
      <div className="mt-4 space-y-2">
        {[1, 2, 3, 4, 5].map((i) => (
          <details key={i} className="rounded-2xl border border-rule bg-sheet p-4" open={i === 1}>
            <summary className="cursor-pointer text-lg font-extrabold">{t(lang, `help.q${i}`)}</summary>
            <p className="mt-2 text-[17px] leading-relaxed">{t(lang, `help.a${i}`)}</p>
          </details>
        ))}
      </div>
    </CitizenShell>
  )
}
