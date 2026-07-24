import { apiPost, apiPostForBlob, API_WS_BASE_URL } from './client'

export const CONVERSATION_WS_URL = `${API_WS_BASE_URL}/api/v1/ws/conversation`

export type WakeTrigger = 'audio' | 'manual'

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

export type ConversationServerMessage = StatusMessage | ListeningStartedMessage | TranscriptMessage

export interface WakeWordTriggerResponse {
  model: string | null
  confidence: number
  trigger: WakeTrigger
  detected_at: string
}

export function triggerWakeWord(): Promise<WakeWordTriggerResponse> {
  return apiPost<WakeWordTriggerResponse>('/api/v1/wake-word/trigger')
}

export function speak(text: string): Promise<Blob> {
  return apiPostForBlob('/api/v1/tts/speak', { text })
}
