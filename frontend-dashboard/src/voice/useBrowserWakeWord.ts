/** Orchestrates client-side wake-word detection (051_Browser_Wake_Word):
 * mic permission -> ONNX model load -> continuous local detection -> on
 * detection, report it (`triggerClientWake`) and capture a few seconds of
 * audio locally -> upload for transcription (`transcribeAudio`).
 *
 * Deliberately does *not* manage transcripts/turns/TTS playback itself —
 * both `triggerClientWake` and `transcribeAudio` cause the backend to
 * publish the same events (`WakeWordEvent`/`TranscriptionEvent`) that
 * server-side/manual triggers already do, which `useConversation`'s
 * existing WebSocket subscription (GET /api/v1/ws/conversation) already
 * broadcasts and reacts to — so this hook only needs to run alongside
 * `useConversation`, not replace or duplicate any of its state machine. */

import { useEffect, useRef, useState } from 'react'
import { triggerClientWake } from '../api/conversation'
import { wakeWordModelUrls } from '../api/wakeWordModels'
import { transcribeAudio } from '../api/stt'
import { startMicrophoneCapture, MicrophoneUnavailable, type AudioCapture } from './audioCapture'
import { WakeWordPipeline, type WakeWordDetection } from './wakeWordPipeline'

export type BrowserWakeWordState =
  | 'disabled'
  | 'requesting_permission'
  | 'loading_models'
  | 'listening'
  | 'capturing'
  | 'error'

export interface UseBrowserWakeWordOptions {
  enabled: boolean
  modelName: string
  sensitivity: number
}

export interface UseBrowserWakeWordResult {
  state: BrowserWakeWordState
  error: string | null
}

// Fixed client-side constant, not yet wired to a DB setting (v1 scope —
// see docs/features/051_Browser_Wake_Word.md's Non-goals). Mirrors the
// backend's own `stt_utterance_seconds` default (5s) closely enough for
// a first version.
const UTTERANCE_SECONDS = 4
const FRAME_MS = 80
const UTTERANCE_FRAME_COUNT = Math.round((UTTERANCE_SECONDS * 1000) / FRAME_MS)

function concatFrames(frames: Int16Array[]): ArrayBuffer {
  const totalLength = frames.reduce((sum, frame) => sum + frame.length, 0)
  const combined = new Int16Array(totalLength)
  let offset = 0
  for (const frame of frames) {
    combined.set(frame, offset)
    offset += frame.length
  }
  return combined.buffer
}

async function uploadUtterance(pcm: ArrayBuffer, detection: WakeWordDetection | null) {
  try {
    await transcribeAudio(pcm, {
      model: detection?.model ?? null,
      confidence: detection?.confidence ?? 1.0,
    })
  } catch {
    // Best-effort — the conversation WS/UI already surfaces STT
    // unavailability via its own status; nothing additional to show here.
  }
}

export function useBrowserWakeWord(options: UseBrowserWakeWordOptions): UseBrowserWakeWordResult {
  const { enabled, modelName, sensitivity } = options
  const [state, setState] = useState<BrowserWakeWordState>('disabled')
  const [error, setError] = useState<string | null>(null)

  // Read via refs, not effect dependencies — a live mic stream + loaded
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

    let cancelled = false
    let capture: AudioCapture | null = null
    let pipeline: WakeWordPipeline | null = null

    async function cleanup() {
      await capture?.stop()
      await pipeline?.dispose()
    }

    async function run() {
      setState('requesting_permission')
      setError(null)

      try {
        capture = await startMicrophoneCapture()
      } catch (err) {
        if (!cancelled) {
          setState('error')
          setError(err instanceof MicrophoneUnavailable ? err.message : String(err))
        }
        return
      }
      if (cancelled) {
        await cleanup()
        return
      }

      setState('loading_models')
      try {
        pipeline = await WakeWordPipeline.load(
          wakeWordModelUrls(modelName),
          modelName,
          sensitivityRef.current,
        )
      } catch (err) {
        if (!cancelled) {
          setState('error')
          setError(String(err))
        }
        await cleanup()
        return
      }
      if (cancelled) {
        await cleanup()
        return
      }

      setState('listening')

      let capturingUtterance = false
      let utteranceFrames: Int16Array[] = []
      let utteranceDetection: WakeWordDetection | null = null

      for await (const frame of capture.frames()) {
        if (cancelled) break

        if (capturingUtterance) {
          utteranceFrames.push(frame)
          if (utteranceFrames.length >= UTTERANCE_FRAME_COUNT) {
            const pcm = concatFrames(utteranceFrames)
            const detection = utteranceDetection
            capturingUtterance = false
            utteranceFrames = []
            utteranceDetection = null
            setState('listening')
            void uploadUtterance(pcm, detection)
          }
          continue
        }

        const detection = await pipeline.processFrame(frame)
        if (detection) {
          capturingUtterance = true
          utteranceDetection = detection
          utteranceFrames = []
          setState('capturing')
          void triggerClientWake(detection.model, detection.confidence).catch(() => {
            // Best-effort — still try to capture+upload the utterance
            // even if this notification call failed.
          })
        }
      }
    }

    void run()

    return () => {
      cancelled = true
      void cleanup()
    }
  }, [enabled, modelName])

  return { state, error }
}
