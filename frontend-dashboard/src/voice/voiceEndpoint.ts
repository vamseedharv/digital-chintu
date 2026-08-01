/** `VoiceEndpoint` (052_Cloud_Voice_Endpoints, `052f`) — the frontend-only
 * capture/wake-detection interface the epic's Phase 1 architecture review
 * called for: one implementation per platform (`BrowserVoiceEndpoint`
 * today; a future WebView/native implementation would satisfy the same
 * interface). The backend never implements this — see
 * docs/features/052_Cloud_Voice_Endpoints.md's Design Decision 2.
 *
 * Deliberately minimal: this interface only covers what `useBrowserWakeWord`
 * already did (start capturing/detecting, stop, report state/error via
 * callbacks) — no capability negotiation, no audio-session transport. That
 * half is `VoiceSessionClient` (voiceSessionClient.ts), used independently
 * by `useConversation`'s own WebSocket connection. */

export type VoiceEndpointState =
  | 'requesting_permission'
  | 'loading_models'
  | 'listening'
  | 'capturing'
  | 'error'

export interface VoiceEndpointCallbacks {
  onStateChange: (state: VoiceEndpointState) => void
  onError: (message: string) => void
}

export interface VoiceEndpoint {
  /** Resolves once detection has stopped for good (cancelled via `stop()`,
   * or the capture stream itself ended) — callers should not await this
   * before calling `stop()`; it drives the whole lifecycle. */
  start(callbacks: VoiceEndpointCallbacks): Promise<void>
  stop(): Promise<void>
}
