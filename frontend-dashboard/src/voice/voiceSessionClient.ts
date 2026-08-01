/** `VoiceSessionClient` protocol framing (052_Cloud_Voice_Endpoints,
 * `052f`) — the client -> server `capability_report` message and the
 * server -> client `session_config` reply, matching
 * docs/architecture/04_API_GUIDELINES.md's documented contract exactly.
 * Sent over `useConversation`'s existing `/ws/conversation` WebSocket
 * connection (see `useConversation.ts`), not a second connection — see
 * Design Decision 2 in docs/features/052_Cloud_Voice_Endpoints.md for why
 * `VoiceSessionClient` is a thin protocol layer, not a connection owner
 * of its own. */

import type { DetectedCapabilities } from './capabilities'

export interface CapabilityReportMessage {
  v: 1
  type: 'capability_report'
  audio_worklet: boolean
  wasm_simd: boolean
  shared_array_buffer: boolean
  media_recorder: boolean
  opus: boolean
  wants_private: boolean
}

export interface SessionConfigMessage {
  v: 1
  type: 'session_config'
  mode: 'broadcast' | 'private'
  stt_provider: string
  audio_format: { sample_rate_hz: number; encoding: string }
}

/** `wantsPrivate` defaults to `false` — no UI anywhere yet lets a user
 * opt into a private session (that surface doesn't exist until a later
 * increment); sending the report at all is what lets the server's
 * negotiated `session_config` reply be introspected/tested end-to-end,
 * see this module's own doc comment. */
export function buildCapabilityReportMessage(
  capabilities: DetectedCapabilities,
  wantsPrivate = false,
): CapabilityReportMessage {
  return {
    v: 1,
    type: 'capability_report',
    audio_worklet: capabilities.audioWorklet,
    wasm_simd: capabilities.wasmSimd,
    shared_array_buffer: capabilities.sharedArrayBuffer,
    media_recorder: capabilities.mediaRecorder,
    opus: capabilities.opus,
    wants_private: wantsPrivate,
  }
}
