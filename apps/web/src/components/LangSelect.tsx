import type { Lang } from '../lib/api'
import { LANGS } from '../lib/i18n'

/** Segmented language switch for headers. */
export default function LangSelect({ value, onChange, compact = false }: { value: Lang; onChange: (l: Lang) => void; compact?: boolean }) {
  return (
    <div className="flex rounded-full bg-paper-deep p-1" role="group" aria-label="Language / भाषा / ಭಾಷೆ">
      {LANGS.map((l) => (
        <button key={l.code} onClick={() => onChange(l.code)} aria-pressed={value === l.code} lang={l.code}
          className={`min-h-10 rounded-full ${compact ? 'px-2.5 text-sm' : 'px-3 text-[15px]'} font-semibold ${value === l.code ? 'bg-sheet text-stamp shadow-sm' : 'text-ink-soft'}`}>
          {l.label}
        </button>
      ))}
    </div>
  )
}
