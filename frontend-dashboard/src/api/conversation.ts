import { apiPost, apiPostForBlob, API_WS_BASE_URL } from './client'
import type { SessionConfigMessage } from '../voice/voiceSessionClient'

export const CONVERSATION_WS_URL = `${API_WS_BASE_URL}/api/v1/ws/conversation`

// 'browser' (051_Browser_Wake_Word): the wake word was detected locally
// in a browser tab, not by the server's own microphone/push-to-talk.
export type WakeTrigger = 'audio' | 'manual' | 'browser'

export interface PipelineComponentStatus {
  enabled: boolean
  reason: string | null
}

export interface WakeWordStatus extends PipelineComponentStatus {
  listening: boolean
  model: string | null
}

export interface SttStatus extends PipelineComponentStatus {
  available: boolean
  model: string | null
}

export interface TtsStatus extends PipelineComponentStatus {
  available: boolean
  voice: string | null
}

export interface StatusMessage {
  type: 'status'
  wake_word: WakeWordStatus
  stt: SttStatus
  tts: TtsStatus
}

export interface ListeningStartedMessage {
  type: 'listening_started'
  trigger: WakeTrigger
  detected_at: string
}

export interface TranscriptMessage {
  type: 'transcript'
  text: string
  confidence: number | null
  transcribed_at: string
  trigger: WakeTrigger
}

// SessionConfigMessage (052_Cloud_Voice_Endpoints, 052e/052f): only ever
// received if this client sent a capability_report first — see
// useConversation.ts's own onopen handler.
export type ConversationServerMessage =
  | StatusMessage
  | ListeningStartedMessage
  | TranscriptMessage
  | SessionConfigMessage

export interface WakeWordTriggerResponse {
  model: string | null
  confidence: number
  trigger: WakeTrigger
  detected_at: string
}

export function triggerWakeWord(): Promise<WakeWordTriggerResponse> {
  return apiPost<WakeWordTriggerResponse>('/api/v1/wake-word/trigger')
}

/** Reports a browser-side wake-word detection (051_Browser_Wake_Word) —
 * the client-side counterpart to `triggerWakeWord()` above, distinguished
 * by `trigger: 'browser'` on the resulting event so the backend's
 * SttRuntime knows to expect the utterance audio via `transcribeAudio()`
 * (src/api/stt.ts) rather than trying to capture it from a server mic. */
export function triggerClientWake(
  model: string | null,
  confidence: number,
): Promise<WakeWordTriggerResponse> {
  return apiPost<WakeWordTriggerResponse>('/api/v1/wake-word/trigger-client', {
    model,
    confidence,
  })
}

export function speak(text: string): Promise<Blob> {
  return apiPostForBlob('/api/v1/tts/speak', { text })
}
