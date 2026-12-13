import { MicIcon } from './ui'

export type MicState = 'idle' | 'listening' | 'busy' | 'speaking'

/** The rubber-stamp mic from the original Steno UI: violet at rest, marigold while listening,
 *  grey and spinning while Steno works, leaf-green with sound waves while Steno speaks (tap to interrupt). */
export default function StampMic({ size = 104, state = 'idle', onClick, label }:
  { size?: number; state?: MicState; onClick: () => void; label: string }) {
  return (
    <button type="button" onClick={onClick} aria-label={label} title={label} data-state={state}
      className={`stamp-mic flex-none ${state === 'idle' ? '' : state}`}
      style={{ width: size, height: size }}>
      <svg className="rim" viewBox="0 0 100 100" aria-hidden="true">
        <defs><path id="rim-path" d="M50,50 m-37,0 a37,37 0 1,1 74,0 a37,37 0 1,1 -74,0" /></defs>
        <circle cx="50" cy="50" r="47" fill="none" stroke="currentColor" strokeOpacity=".55" strokeWidth="1.2" />
        <circle cx="50" cy="50" r="30" fill="none" stroke="currentColor" strokeOpacity=".55" strokeWidth="1.2" />
        <text><textPath href="#rim-path" startOffset="0" textLength="230" lengthAdjust="spacing">
          ಹೇಳಿ · बोलिए · speak · ಹೇಳಿ · बोलिए · speak ·</textPath></text>
      </svg>
      {state === 'speaking'
        ? <span className="relative flex h-[30%] items-end gap-[3px]" aria-hidden="true">{[0, 1, 2, 3].map((i) => <i key={i} className="wave" style={{ animationDelay: `${i * 0.12}s` }} />)}</span>
        : <span className="relative"><MicIcon size={Math.round(size * 0.3)} /></span>}
    </button>
  )
}
