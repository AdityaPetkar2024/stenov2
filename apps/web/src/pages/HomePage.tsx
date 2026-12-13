import { useNavigate } from 'react-router-dom'
import { SiteFooter, SiteHeader } from '../components/SiteChrome'
import StampMic from '../components/StampMic'
import { t } from '../lib/i18n'
import { useLang } from '../lib/lang'
import { activeRole } from '../lib/session'

export default function HomePage() {
  const [lang] = useLang()
  const nav = useNavigate()
  const role = activeRole()
  const start = () => (role === 'officer' ? window.location.assign('/admin') : nav(role === 'citizen' ? '/app' : '/login?as=citizen'))
  const steps = [1, 2, 3].map((i) => ({ n: i, title: t(lang, `home.step${i}`), body: t(lang, `home.step${i}_body`) }))
  const depts = [
    { icon: '⚡', key: 'electricity', live: true },
    { icon: '🍚', key: 'ration', live: true },
    { icon: '🧾', key: 'itr', live: false },
  ]
  return (
    <div className="min-h-full">
      <SiteHeader />
      <main>
        <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 pb-10 pt-10 md:grid-cols-[1.3fr_1fr] md:pt-16">
          <div>
            <p className="inline-block rounded-full bg-marigold/30 px-3 py-1 text-sm font-bold text-ink">{t(lang, 'home.badge')}</p>
            <p className="mt-3 text-[22px] font-extrabold text-ink" data-testid="hero-tagline">{t(lang, 'tagline')}</p>
            <h1 className="mt-4 whitespace-pre-line text-[clamp(44px,8vw,84px)] font-extrabold leading-[1.02] text-stamp">{t(lang, 'login.title')}</h1>
            <p className="mt-5 max-w-xl text-[20px] text-ink-soft">{t(lang, 'home.lede')}</p>
            <div className="mt-7 flex flex-wrap gap-3">
              {role !== 'officer' && (
                <button onClick={start} className="min-h-16 rounded-2xl bg-stamp px-7 text-xl font-extrabold text-white shadow-md" data-testid="hero-start">
                  🎙️ {t(lang, 'home.cta_start')}
                </button>)}
              {role !== 'citizen' && (
                <button onClick={() => (role === 'officer' ? window.location.assign('/admin') : nav('/login?as=officer'))} data-testid="hero-officer"
                  className="min-h-16 rounded-2xl border-2 border-stamp bg-sheet px-6 text-lg font-bold text-stamp">
                  🏛️ {t(lang, role === 'officer' ? 'home.officer_desk' : 'home.officer_login')}
                </button>)}
            </div>
          </div>
          <div className="relative mx-auto grid w-full max-w-sm place-items-center rounded-[32px] bg-sheet p-8 shadow-xl ring-1 ring-rule">
            <StampMic size={150} onClick={start} label={t(lang, 'home.cta_start')} />
            <p className="mt-5 text-center text-lg font-semibold text-ink-soft">{t(lang, 'home.mic_hint')}</p>
            <div className="mt-5 w-full rounded-2xl bg-paper p-4 font-[var(--font-letter)] text-[15px] leading-relaxed text-ink">
              <div className="text-xs font-bold uppercase tracking-wide text-ink-soft">{t(lang, 'home.preview_label')}</div>
              <div className="mt-1">To: Assistant Executive Engineer (Ele.), BESCOM</div>
              <div>Sub: Excess bill — Account No. …</div>
              <div className="draft-stamp mt-3 inline-block px-2 py-0.5 text-xs font-bold">{t(lang, 'home.preview_stamp')}</div>
            </div>
          </div>
        </section>

        <section id="how" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-10">
          <h2 className="text-3xl font-extrabold text-ink">{t(lang, 'home.how_title')}</h2>
          <ol className="mt-6 grid gap-4 md:grid-cols-3">
            {steps.map((s) => (
              <li key={s.n} className="rounded-3xl bg-sheet p-6 ring-1 ring-rule">
                <span className="grid h-12 w-12 place-items-center rounded-full bg-stamp text-xl font-extrabold text-white">{s.n}</span>
                <h3 className="mt-4 text-xl font-extrabold text-stamp">{s.title}</h3>
                <p className="mt-2 text-ink-soft">{s.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="departments" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-10">
          <h2 className="text-3xl font-extrabold text-ink">{t(lang, 'home.depts_title')}</h2>
          <div className="mt-6 grid gap-4 md:grid-cols-3">
            {depts.map((d) => (
              <div key={d.key} className={`rounded-3xl p-6 ring-1 ring-rule ${d.live ? 'bg-sheet' : 'bg-paper-deep/60'}`}>
                <div className="flex items-center justify-between">
                  <span className="text-4xl" aria-hidden>{d.icon}</span>
                  <span className={`rounded-full px-3 py-1 text-sm font-bold ${d.live ? 'bg-leaf/15 text-leaf' : 'bg-ink/10 text-ink-soft'}`}>
                    {d.live ? t(lang, 'home.live') : t(lang, 'home.soon')}
                  </span>
                </div>
                <h3 className="mt-3 text-xl font-extrabold text-stamp">{t(lang, `home.dept_${d.key}`)}</h3>
                <p className="mt-1 text-ink-soft">{t(lang, `home.dept_${d.key}_body`)}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="rights" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-10">
          <div className="grid gap-6 rounded-[32px] bg-stamp p-8 text-white md:grid-cols-2">
            <div>
              <h2 className="text-3xl font-extrabold">{t(lang, 'home.rights_title')}</h2>
              <p className="mt-3 text-lg opacity-90">{t(lang, 'home.rights_body')}</p>
            </div>
            <ul className="grid gap-2 self-center text-lg">
              {[1, 2, 3].map((i) => <li key={i} className="rounded-2xl bg-white/10 px-4 py-3">✓ {t(lang, `home.rights_point${i}`)}</li>)}
            </ul>
          </div>
        </section>
      </main>
      <SiteFooter />
    </div>
  )
}
