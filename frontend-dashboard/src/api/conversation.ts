import { API_BASE_URL, ApiError, apiGet, apiPost } from './client'

export type PipelineState = 'idle' | 'listening' | 'thinking' | 'speaking'

export interface StateMessage {
  type: 'state'
  state: PipelineState
}

export interface TranscriptMessage {
  type: 'transcript'
  text: string
  trigger: 'audio' | 'manual' | 'browser'
}

export interface SpeakMessage {
  type: 'speak'
  text: string
}

export interface ErrorMessage {
  type: 'error'
  message: string
}

export type ConversationMessage = StateMessage | TranscriptMessage | SpeakMessage | ErrorMessage

const PIPELINE_STATES: readonly PipelineState[] = ['idle', 'listening', 'thinking', 'speaking']

/**
 * Defensively parses a raw WS text frame — the server is trusted, but a
 * malformed/unexpected payload should be dropped, not crash the UI.
 */
export function parseConversationMessage(raw: string): ConversationMessage | null {
  let data: unknown
  try {
    data = JSON.parse(raw)
  } catch {
    return null
  }
  if (typeof data !== 'object' || data === null || !('type' in data)) return null

  switch ((data as { type: unknown }).type) {
    case 'state': {
      const { state } = data as { state?: unknown }
      return typeof state === 'string' && PIPELINE_STATES.includes(state as PipelineState)
        ? { type: 'state', state: state as PipelineState }
        : null
    }
    case 'transcript': {
      const { text, trigger } = data as { text?: unknown; trigger?: unknown }
      return typeof text === 'string' &&
        (trigger === 'audio' || trigger === 'manual' || trigger === 'browser')
        ? { type: 'transcript', text, trigger }
        : null
    }
    case 'speak': {
      const { text } = data as { text?: unknown }
      return typeof text === 'string' ? { type: 'speak', text } : null
    }
    case 'error': {
      const { message } = data as { message?: unknown }
      return typeof message === 'string' ? { type: 'error', message } : null
    }
    default:
      return null
  }
}

export function conversationWebSocketUrl(): string {
  // http(s) -> ws(s), mirroring API_BASE_URL's own VITE_API_BASE_URL
  // derivation — no separate VITE_WS_BASE_URL exists, same origin is
  // always right for this app's REST API too.
  return `${API_BASE_URL.replace(/^http/, 'ws')}/api/v1/conversation/ws`
}

export interface ConversationStatusResponse {
  state: PipelineState
  connections: number
}

export function fetchConversationStatus(): Promise<ConversationStatusResponse> {
  return apiGet<ConversationStatusResponse>('/api/v1/conversation/status')
}

interface WakeWordTriggerResponse {
  model: string | null
  confidence: number
  trigger: 'audio' | 'manual'
  detected_at: string
}

/** Push-to-talk fallback for devices that can't do browser mic capture
 * (see micCapture.ts's isMicCaptureSupported) — reuses 011's existing
 * REST endpoint, which drives the *server's own* microphone. */
export function triggerListening(): Promise<WakeWordTriggerResponse> {
  return apiPost<WakeWordTriggerResponse>('/api/v1/wake-word/trigger')
}

export interface ConversationListenResponse {
  accepted: boolean
  reason: string | null
}

/** Uploads a browser-captured utterance (mono 16kHz PCM16, see
 * micCapture.ts) for the backend to transcribe — the browser-mic
 * counterpart to triggerListening() above, for a client device that
 * isn't the machine running the backend. A direct fetch, not
 * apiPost/apiGet, since the body is binary, not JSON — same precedent
 * as speakText() below. */
export async function uploadUtterance(pcm: ArrayBuffer): Promise<ConversationListenResponse> {
  const response = await fetch(`${API_BASE_URL}/api/v1/conversation/listen`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream' },
    body: pcm,
  })

  if (!response.ok) {
    throw new ApiError('Request to /api/v1/conversation/listen failed', response.status)
  }

  return (await response.json()) as ConversationListenResponse
}

/** Fetches the WAV audio for the echoed transcript — the client, not the
 * server, drives playback timing (see useConversation.ts). */
export async function speakText(text: string): Promise<Blob> {
  const response = await fetch(`${API_BASE_URL}/api/v1/tts/speak`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  })

  if (!response.ok) {
    throw new ApiError('Request to /api/v1/tts/speak failed', response.status)
  }

  return response.blob()
}
