import { useEffect, useState } from 'react'
import { api } from './api'
import { browserSTT, getVoiceState, onVoiceState, type VoiceState } from './voice'

/** Sarvam speech-to-text on the server when its key is set, else the browser's own recogniser. */
export function useVoiceMode(): 'server' | 'browser' {
  const [mode, setMode] = useState<'server' | 'browser'>(browserSTT() ? 'browser' : 'server')
  useEffect(() => {
    api.health().then((h) => setMode(h.providers.voice === 'sarvam' || !browserSTT() ? 'server' : 'browser')).catch(() => {})
  }, [])
  return mode
}

/** The one shared voice state: idle | listening | processing | speaking. */
export function useVoiceState(): VoiceState {
  const [s, setS] = useState<VoiceState>(getVoiceState())
  useEffect(() => onVoiceState(setS), [])
  return s
}
