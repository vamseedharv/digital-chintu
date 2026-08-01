/** `BrowserVoiceEndpoint` (052_Cloud_Voice_Endpoints, `052f`) — the browser
 * tab's `VoiceEndpoint` implementation. Extracted, behavior-preserving,
 * from `useBrowserWakeWord.ts`'s own effect body (051_Browser_Wake_Word) —
 * mic permission -> ONNX model load -> continuous local detection -> on
 * detection, report it (`triggerClientWake`) and capture a few seconds of
 * audio locally -> upload for transcription (`transcribeAudio`). See
 * `voiceEndpoint.ts` for why this interface exists and stays
 * frontend-only.
 *
 * Deliberately does *not* manage transcripts/turns/TTS playback itself —
 * both `triggerClientWake` and `transcribeAudio` cause the backend to
 * publish the same events (`WakeWordEvent`/`TranscriptionEvent`) that
 * server-side/manual triggers already do, which `useConversation`'s
 * existing WebSocket subscription (GET /api/v1/ws/conversation) already
 * broadcasts and reacts to — so this class only needs to run alongside
 * `useConversation`, not replace or duplicate any of its state machine. */

import { triggerClientWake } from '../api/conversation'
import { transcribeAudio } from '../api/stt'
import { startMicrophoneCapture, MicrophoneUnavailable, type AudioCapture } from './audioCapture'
import { WakeWordPipeline, type WakeWordDetection, type WakeWordModelUrls } from './wakeWordPipeline'
import type { VoiceEndpoint, VoiceEndpointCallbacks } from './voiceEndpoint'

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

export class BrowserVoiceEndpoint implements VoiceEndpoint {
  private readonly modelUrls: WakeWordModelUrls
  private readonly modelName: string
  // A getter, not a fixed value: sensitivity may change (a settings
  // slider) without this endpoint being torn down and restarted — read
  // fresh only at pipeline-load time, same as useBrowserWakeWord's own
  // sensitivityRef did before this extraction.
  private readonly getSensitivity: () => number
  private cancelled = false
  private capture: AudioCapture | null = null
  private pipeline: WakeWordPipeline | null = null

  constructor(modelUrls: WakeWordModelUrls, modelName: string, getSensitivity: () => number) {
    this.modelUrls = modelUrls
    this.modelName = modelName
    this.getSensitivity = getSensitivity
  }

  async start(callbacks: VoiceEndpointCallbacks): Promise<void> {
    callbacks.onStateChange('requesting_permission')

    try {
      this.capture = await startMicrophoneCapture()
    } catch (err) {
      if (!this.cancelled) {
        callbacks.onStateChange('error')
        callbacks.onError(err instanceof MicrophoneUnavailable ? err.message : String(err))
      }
      return
    }
    if (this.cancelled) {
      await this.stop()
      return
    }

    callbacks.onStateChange('loading_models')
    try {
      this.pipeline = await WakeWordPipeline.load(
        this.modelUrls,
        this.modelName,
        this.getSensitivity(),
      )
    } catch (err) {
      if (!this.cancelled) {
        callbacks.onStateChange('error')
        callbacks.onError(String(err))
      }
      await this.stop()
      return
    }
    if (this.cancelled) {
      await this.stop()
      return
    }

    callbacks.onStateChange('listening')

    let capturingUtterance = false
    let utteranceFrames: Int16Array[] = []
    let utteranceDetection: WakeWordDetection | null = null

    for await (const frame of this.capture.frames()) {
      if (this.cancelled) break

      if (capturingUtterance) {
        utteranceFrames.push(frame)
        if (utteranceFrames.length >= UTTERANCE_FRAME_COUNT) {
          const pcm = concatFrames(utteranceFrames)
          const detection = utteranceDetection
          capturingUtterance = false
          utteranceFrames = []
          utteranceDetection = null
          callbacks.onStateChange('listening')
          void uploadUtterance(pcm, detection)
        }
        continue
      }

      const detection = await this.pipeline.processFrame(frame)
      if (detection) {
        capturingUtterance = true
        utteranceDetection = detection
        utteranceFrames = []
        callbacks.onStateChange('capturing')
        void triggerClientWake(detection.model, detection.confidence).catch(() => {
          // Best-effort — still try to capture+upload the utterance
          // even if this notification call failed.
        })
      }
    }
  }

  async stop(): Promise<void> {
    this.cancelled = true
    await this.capture?.stop()
    await this.pipeline?.dispose()
  }
}
