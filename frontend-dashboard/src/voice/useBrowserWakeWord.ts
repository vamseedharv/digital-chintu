/** Thin React wrapper around `BrowserVoiceEndpoint` (051_Browser_Wake_Word,
 * restructured behind the `VoiceEndpoint` interface in
 * 052_Cloud_Voice_Endpoints' `052f`) — owns only the React state
 * (`state`/`error`) and the endpoint's lifecycle (construct on
 * enable/model change, `stop()` on disable/unmount/model change). All
 * capture/detection/upload logic lives in `browserVoiceEndpoint.ts`. */

import { useEffect, useRef, useState } from 'react'
import { wakeWordModelUrls } from '../api/wakeWordModels'
import { BrowserVoiceEndpoint } from './browserVoiceEndpoint'
import type { VoiceEndpointState } from './voiceEndpoint'

export type BrowserWakeWordState = 'disabled' | VoiceEndpointState

export interface UseBrowserWakeWordOptions {
  enabled: boolean
  modelName: string
  sensitivity: number
}

export interface UseBrowserWakeWordResult {
  state: BrowserWakeWordState
  error: string | null
}

export function useBrowserWakeWord(options: UseBrowserWakeWordOptions): UseBrowserWakeWordResult {
  const { enabled, modelName, sensitivity } = options
  const [state, setState] = useState<BrowserWakeWordState>('disabled')
  const [error, setError] = useState<string | null>(null)

  // Read via a ref, not an effect dependency — a live mic stream + loaded
  // ONNX sessions must not be torn down and rebuilt just because the
  // sensitivity slider moved; only `enabled`/`modelName` changing should
  // do that (a different model has different model files entirely).
  const sensitivityRef = useRef(sensitivity)
  sensitivityRef.current = sensitivity

  useEffect(() => {
    if (!enabled) {
      setState('disabled')
      setError(null)
      return
    }

    setError(null)
    let cancelled = false
    const endpoint = new BrowserVoiceEndpoint(
      wakeWordModelUrls(modelName),
      modelName,
      () => sensitivityRef.current,
    )

    void endpoint.start({
      onStateChange: (nextState) => {
        if (!cancelled) setState(nextState)
      },
      onError: (message) => {
        if (!cancelled) setError(message)
      },
    })

    return () => {
      cancelled = true
      void endpoint.stop()
    }
  }, [enabled, modelName])

  return { state, error }
}
