import { useEffect, useRef } from 'react'
import type { Lang } from '../lib/api'
import { setLang, useLangChosen } from '../lib/lang'

const OPTIONS: { code: Lang; label: string; line: string }[] = [
  { code: 'en', label: 'English', line: 'Continue in English' },
  { code: 'hi', label: 'हिंदी', line: 'हिंदी में आगे बढ़ें' },
  { code: 'kn', label: 'ಕನ್ನಡ', line: 'ಕನ್ನಡದಲ್ಲಿ ಮುಂದುವರಿಸಿ' },
]

/** First visit: pick a language before anything else. Remembered; change it later from the header or profile. */
export default function LanguageModal() {
  const [chosen] = useLangChosen()
  const first = useRef<HTMLButtonElement>(null)
  useEffect(() => { if (!chosen) first.current?.focus() }, [chosen])
  if (chosen || window.location.pathname.startsWith('/admin')) return null  // the officer desk is in English
  return (
    <div className="fixed inset-0 z-[60] grid place-items-center bg-ink/55 p-4 backdrop-blur-sm" role="dialog" aria-modal="true" aria-labelledby="lang-title">
      <div className="w-full max-w-md rounded-3xl bg-sheet p-6 shadow-2xl">
        <div className="text-[30px] font-extrabold leading-none tracking-tight text-stamp">steno</div>
        <p className="mt-2 text-sm font-semibold leading-snug text-ink-soft" data-testid="modal-tagline">
          <span lang="hi">आवाज़ से समाधान तक</span> · <span lang="en">From Voice to Resolution.</span> · <span lang="kn">ಧ್ವನಿಯಿಂದ ಪರಿಹಾರದವರೆಗೆ</span>
        </p>
        <h2 id="lang-title" className="mt-4 text-2xl font-extrabold leading-snug text-ink">
          Choose your language<br /><span className="text-xl text-ink-soft">भाषा चुनें · ಭಾಷೆ ಆಯ್ಕೆಮಾಡಿ</span>
        </h2>
        <div className="mt-5 grid gap-3">
          {OPTIONS.map((o, i) => (
            <button key={o.code} ref={i === 0 ? first : undefined} onClick={() => setLang(o.code)} lang={o.code}
              data-lang={o.code}
              className="flex min-h-[72px] items-center justify-between rounded-2xl border-2 border-stamp bg-paper px-5 text-left text-stamp hover:bg-stamp hover:text-white focus:bg-stamp focus:text-white">
              <span className="text-[26px] font-extrabold">{o.label}</span>
              <span className="text-base opacity-80">{o.line} →</span>
            </button>
          ))}
        </div>
        <p className="mt-4 text-sm text-ink-soft">You can change this any time from the top bar. · इसे कभी भी ऊपर से बदल सकते हैं. · ಇದನ್ನು ಯಾವಾಗ ಬೇಕಾದರೂ ಮೇಲಿನಿಂದ ಬದಲಿಸಬಹುದು.</p>
      </div>
    </div>
  )
}
