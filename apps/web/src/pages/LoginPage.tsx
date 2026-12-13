import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import StampMic from '../components/StampMic'
import { SpeakerIcon } from '../components/ui'
import { api, type Lang } from '../lib/api'
import LangSelect from '../components/LangSelect'
import { t } from '../lib/i18n'
import { getLang, useLang } from '../lib/lang'
import { activeRole, clearSession, setSession } from '../lib/session'
import { useVoiceMode } from '../lib/useVoiceMode'
import { listen, speak, type Listener } from '../lib/voice'

const digitsOf = (s: string) => s.replace(/[೦-೯]/g, (d) => String('೦೧೨೩೪೫೬೭೮೯'.indexOf(d))).replace(/[०-९]/g, (d) => String('०१२३४५६७८९'.indexOf(d))).replace(/\D/g, '')
const spaced = (s: string) => s.split('').join(' ')

export default function LoginPage({ initial = 'choose' }: { initial?: 'choose' | 'citizen' | 'officer' }) {
  const nav = useNavigate()
  const [params] = useSearchParams()
  const voiceMode = useVoiceMode()
  const [lang, setLang] = useLang()
  const asParam = params.get('as')
  const [mode, setMode] = useState<'choose' | 'citizen' | 'officer'>(asParam === 'citizen' || asParam === 'officer' ? asParam : initial)
  const [phone, setPhone] = useState('')
  const [name, setName] = useState('')
  const [oid, setOid] = useState('')
  const [pin, setPin] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [rec, setRec] = useState<Listener | null>(null)
  const [speaking, setSpeaking] = useState(false)
  const greeted = useRef(false)
  const [signedIn, setSignedIn] = useState(activeRole())
  const [depts, setDepts] = useState<string[]>(['electricity', 'ration'])
  const [dept, setDept] = useState('electricity')
  const [otpMode, setOtpMode] = useState<string | false>(false)
  const [codeSent, setCodeSent] = useState(false)
  const [code, setCode] = useState('')
  const [wait, setWait] = useState(0)
  const [demoLogin, setDemoLogin] = useState<{ phone: string; code: string } | null>(null)
  useEffect(() => { api.health().then((h) => { const d: string[] = h.providers?.officer_departments ?? []; if (d.length) { setDepts(d); setDept(d[0]) }; setOtpMode(h.providers?.citizen_otp || false); setDemoLogin(h.providers?.demo_login ?? null) }).catch(() => {}) }, [])
  useEffect(() => { if (wait <= 0) return; const id = setTimeout(() => setWait(wait - 1), 1000); return () => clearTimeout(id) }, [wait])


  async function guide(key = mode === 'citizen' ? 'login.guide_phone' : 'login.guide', l = lang, vars?: Record<string, string>) {
    let text = t(l, key)
    for (const [k, v] of Object.entries(vars ?? {})) text = text.replace(`{${k}}`, v)
    setSpeaking(true)
    await speak(text, l)
    setSpeaking(false)
  }

  // Browsers only allow sound after a first tap: greet on the first touch anywhere, and try once on load.
  useEffect(() => {
    const once = () => { if (!greeted.current) { greeted.current = true; window.setTimeout(() => guide(mode === 'citizen' ? 'login.guide_phone' : 'login.guide', getLang()), 60) } }
    window.addEventListener('pointerdown', once, { once: true })
    return () => window.removeEventListener('pointerdown', once)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  function openCitizen() { setMode('citizen'); setErr(''); greeted.current = true; guide('login.guide_phone') }

  function mic() {
    if (rec) { rec.stop(); return }
    setErr('')
    const l = listen(lang, voiceMode, async ({ text, blob }) => {
      let d = text ? digitsOf(text) : ''
      if (!text && blob) {
        setBusy(true)
        try { const r = await api.listenLogin(blob, lang); d = r.phone || digitsOf(r.transcript) } catch (e) { setErr(String((e as Error).message)) }
        finally { setBusy(false) }
      }
      if (d) { const p = d.slice(-10); setPhone(p); guide('login.guide_heard', lang, { phone: spaced(p) }) }
    }, () => setRec(null), (k) => setErr(t(lang, k === 'denied' ? 'ws.mic_denied' : 'ws.mic_error')))
    setRec(l)
  }

  async function citizenGo() {
    const d = digitsOf(phone)
    if (!/^[6-9]\d{9}$/.test(d.slice(-10))) { setErr(t(lang, 'login.bad_phone')); return }
    setBusy(true); setErr('')
    try {
      if (otpMode) {
        // phone + one-time code: first ask for the SMS, then check the code
        if (!codeSent) {
          const r = await api.otpSend(d)
          setCodeSent(true); setWait(r.resend_after_s ?? 30); setCode('')
          guide('login.otp_sent', lang, { phone: spaced(d.slice(-10)) })
          return
        }
        if (!/^\d{4,10}$/.test(code.trim())) { setErr(t(lang, 'login.otp_bad')); return }
        const r = await api.otpVerify(d, code.trim(), name)
        setSession({ token: r.token, role: 'citizen', name: r.name, phone_masked: r.phone_masked })
        nav('/app', { replace: true })
        return
      }
      const r = await api.loginCitizen(d, name)
      setSession({ token: r.token, role: 'citizen', name: r.name, phone_masked: r.phone_masked })
      nav('/app', { replace: true })
    } catch (e) {
      const st = (e as { status?: number }).status
      setErr(st === 401 ? t(lang, 'login.otp_wrong') : (e as Error).message)
    } finally { setBusy(false) }
  }

  async function resend() {
    setCodeSent(false); setCode('')
    setBusy(true); setErr('')
    try { const r = await api.otpSend(digitsOf(phone)); setCodeSent(true); setWait(r.resend_after_s ?? 30) }
    catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }

  async function officerGo() {
    setBusy(true); setErr('')
    try {
      const r = await api.loginOfficer(oid, pin, dept)
      setSession({ token: r.token, role: 'officer', name: r.name, department: r.department, department_label: r.department_label })
      window.location.assign('/admin')
    } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }

  return (
    <div className="min-h-full">
      <header className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-rule bg-paper/90 px-4 py-3 backdrop-blur">
        <Link to="/" className="flex flex-col leading-none" aria-label="Steno home">
          <span className="text-[28px] font-extrabold tracking-tight text-stamp">steno</span>
          <span className="mt-0.5 text-xs font-semibold text-ink-soft">{t(lang, 'tagline')}</span>
        </Link>
        <LangSelect value={lang} onChange={(l: Lang) => { setLang(l); greeted.current = true; guide(mode === 'citizen' ? 'login.guide_phone' : 'login.guide', l) }} />
      </header>

      <main className="mx-auto max-w-xl px-5 pb-16">
        <section className="pt-8">
          <h1 className="whitespace-pre-line text-[clamp(44px,13vw,76px)] font-extrabold leading-[1.05] text-stamp">{t(lang, 'login.title')}</h1>
          <p className="mt-4 text-[19px] text-ink-soft">{t(lang, 'login.lede')}</p>
          <button onClick={() => { greeted.current = true; guide() }}
            className={`mt-5 flex min-h-14 items-center gap-3 rounded-2xl px-5 text-lg font-bold ${speaking ? 'bg-marigold text-ink' : 'bg-sheet text-stamp ring-1 ring-rule'}`}>
            <SpeakerIcon size={26} /> {t(lang, 'login.hear')}
          </button>
        </section>

        {signedIn && (
          <section className="mt-8 rounded-3xl bg-sheet p-5 shadow-sm ring-1 ring-rule" data-testid="signed-in-card">
            <p className="text-xl font-extrabold text-ink">{t(lang, signedIn === 'citizen' ? 'login.signed_in_citizen' : 'login.signed_in_officer')}</p>
            <button onClick={() => (signedIn === 'officer' ? window.location.assign('/admin') : nav('/app'))}
              className="mt-4 min-h-14 w-full rounded-2xl bg-stamp text-xl font-extrabold text-white">
              {t(lang, signedIn === 'citizen' ? 'home.my_complaints' : 'home.officer_desk')} →
            </button>
            <button onClick={() => { clearSession(signedIn); setSignedIn(null) }} className="mt-3 w-full text-ink-soft underline" data-testid="switch-role">
              {t(lang, 'login.switch')}
            </button>
          </section>
        )}

        {!signedIn && mode === 'choose' && (
          <section className="mt-8 grid gap-4">
            <button onClick={openCitizen} className="flex min-h-28 items-center gap-4 rounded-3xl bg-stamp px-6 text-left text-white shadow-md">
              <span className="text-5xl" aria-hidden>🙋</span>
              <span><span className="block text-3xl font-extrabold">{t(lang, 'login.citizen')}</span>
                <span className="block text-lg opacity-90">{t(lang, 'login.citizen_sub')}</span></span>
            </button>
            <button onClick={() => { setMode('officer'); setErr('') }} className="flex min-h-20 items-center gap-4 rounded-3xl border-2 border-stamp bg-sheet px-6 text-left text-stamp">
              <span className="text-4xl" aria-hidden>🏛️</span>
              <span><span className="block text-2xl font-extrabold">{t(lang, 'login.officer')}</span>
                <span className="block text-base text-ink-soft">{t(lang, 'login.officer_sub')}</span></span>
            </button>
          </section>
        )}

        {!signedIn && mode === 'citizen' && (
          <section className="mt-8 rounded-3xl bg-sheet p-5 shadow-sm ring-1 ring-rule">
            <div className="flex items-center gap-4">
              <StampMic size={92} onClick={mic} state={busy ? 'busy' : rec ? 'listening' : 'idle'} label={t(lang, 'login.say_number')} />
              <div className="text-lg font-semibold text-ink-soft">{t(lang, 'login.say_number')}</div>
            </div>
            {demoLogin && (
              <div data-testid="demo-login" className="mt-5 rounded-2xl border-2 border-dashed border-stamp bg-paper p-4 text-ink">
                <p className="font-extrabold text-stamp">Demo login for judges</p>
                <p className="mt-1 text-lg">Mobile: <b className="font-mono">{demoLogin.phone}</b> · OTP: <b className="font-mono">{demoLogin.code}</b></p>
                <p className="text-sm text-ink-soft">Any 10-digit number works with this code. No SMS is sent in demo mode.</p>
                <button type="button" onClick={() => { setPhone(demoLogin.phone); setCodeSent(false); setErr('') }}
                  className="mt-2 rounded-xl bg-stamp px-4 py-2 font-bold text-white">Use demo number</button>
              </div>
            )}
            <label className="mt-5 block text-sm font-semibold text-ink-soft">{t(lang, 'login.phone')}
              <input value={phone} onChange={(e) => { setPhone(e.target.value); setCodeSent(false) }} inputMode="numeric" autoComplete="tel"
                className="mt-1 block min-h-16 w-full rounded-2xl border-[1.5px] border-rule bg-paper px-4 font-mono text-3xl tracking-widest text-ink outline-none focus:border-stamp-bright"
                placeholder="98450 12345" />
            </label>
            <label className="mt-4 block text-sm font-semibold text-ink-soft">{t(lang, 'login.name')}
              <input value={name} onChange={(e) => setName(e.target.value)} autoComplete="name"
                className="mt-1 block min-h-14 w-full rounded-2xl border-[1.5px] border-rule bg-paper px-4 text-xl outline-none focus:border-stamp-bright" />
            </label>
            {otpMode && codeSent && (
              <div className="mt-4">
                <p className="text-base text-ink">{t(lang, 'login.otp_sent').replace('{phone}', '******' + digitsOf(phone).slice(-4))}</p>
                <label className="mt-2 block text-sm font-semibold text-ink-soft">{t(lang, 'login.otp')}
                  <input data-testid="otp" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 10))}
                    inputMode="numeric" autoComplete="one-time-code" autoFocus
                    onKeyDown={(e) => { if (e.key === 'Enter') void citizenGo() }}
                    className="mt-1 block min-h-16 w-full rounded-2xl border-[1.5px] border-rule bg-paper px-4 font-mono text-3xl tracking-[0.4em] text-ink outline-none focus:border-stamp-bright"
                    placeholder="••••••" />
                </label>
                <button onClick={resend} disabled={busy || wait > 0} className="mt-2 text-stamp underline disabled:text-ink-soft disabled:no-underline">
                  {wait > 0 ? t(lang, 'login.otp_resend_in').replace('{s}', String(wait)) : t(lang, 'login.otp_resend')}
                </button>
              </div>
            )}
            {err && <p className="mt-3 font-semibold text-danger">{err}</p>}
            <button data-testid="citizen-continue" onClick={citizenGo} disabled={busy} className="mt-5 min-h-16 w-full rounded-2xl bg-stamp text-2xl font-extrabold text-white disabled:opacity-50">
              {otpMode && !codeSent ? t(lang, 'login.otp_get') : otpMode ? t(lang, 'login.otp_verify') : t(lang, 'login.continue')} →
            </button>
            <button onClick={() => setMode('choose')} className="mt-3 w-full text-ink-soft underline">{t(lang, 'login.back')}</button>
          </section>
        )}

        {!signedIn && mode === 'officer' && (
          <section className="mt-8 rounded-3xl bg-sheet p-5 shadow-sm ring-1 ring-rule">
            <h2 className="text-2xl font-extrabold text-stamp">🏛️ {t(lang, 'login.officer')}</h2>
            <fieldset className="mt-4" data-testid="officer-dept">
              <legend className="text-sm font-semibold text-ink-soft">{t(lang, 'login.department')}</legend>
              <div className="mt-1 grid gap-2">
                {depts.map((d) => (
                  <label key={d} className={`flex min-h-12 cursor-pointer items-center gap-3 rounded-2xl border-[1.5px] px-4 text-lg font-semibold ${dept === d ? 'border-stamp bg-stamp/5 text-stamp' : 'border-rule bg-paper text-ink'}`}>
                    <input type="radio" name="dept" value={d} checked={dept === d} onChange={() => setDept(d)} className="accent-[var(--color-stamp)]" />
                    {t(lang, `login.dept_${d}`)}
                  </label>))}
              </div>
              <p className="mt-1 text-xs text-ink-soft">{t(lang, 'login.dept_hint')}</p>
            </fieldset>
            <label className="mt-4 block text-sm font-semibold text-ink-soft">{t(lang, 'login.officer_id')}
              <input value={oid} onChange={(e) => setOid(e.target.value)} autoComplete="username"
                className="mt-1 block min-h-14 w-full rounded-2xl border-[1.5px] border-rule bg-paper px-4 text-xl outline-none focus:border-stamp-bright" placeholder="AEE-Jayanagar" />
            </label>
            <label className="mt-4 block text-sm font-semibold text-ink-soft">{t(lang, 'login.pin')}
              <input value={pin} onChange={(e) => setPin(e.target.value)} type="password" autoComplete="current-password"
                onKeyDown={(e) => e.key === 'Enter' && officerGo()}
                className="mt-1 block min-h-14 w-full rounded-2xl border-[1.5px] border-rule bg-paper px-4 text-xl outline-none focus:border-stamp-bright" />
            </label>
            {err && <p className="mt-3 font-semibold text-danger">{err}</p>}
            <button onClick={officerGo} disabled={busy || !pin} className="mt-5 min-h-14 w-full rounded-2xl bg-stamp text-xl font-extrabold text-white disabled:opacity-50">
              {t(lang, 'login.continue')} →
            </button>
            <button onClick={() => setMode('choose')} className="mt-3 w-full text-ink-soft underline">{t(lang, 'login.back')}</button>
          </section>
        )}
      </main>
    </div>
  )
}
