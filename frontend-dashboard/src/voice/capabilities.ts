/** Real device/browser capability detection (052_Cloud_Voice_Endpoints,
 * `052g`) — feeds `voiceSessionClient.ts`'s `capability_report` message.
 * Replaces the "browser client silently assumes AudioWorklet+WASM support
 * with no fallback path" gap flagged by the epic's own Phase 1 Gap
 * Analysis. Detection only; graceful degradation (falling back to
 * push-to-talk-only when `audioWorklet` is false) is
 * `useBrowserWakeWord`/`audioCapture.ts`'s own existing job — see
 * `MicrophoneUnavailable`'s handling there, unchanged by this module. */

export interface DetectedCapabilities {
  audioWorklet: boolean
  wasmSimd: boolean
  sharedArrayBuffer: boolean
  mediaRecorder: boolean
  opus: boolean
}

function detectAudioWorklet(): boolean {
  return typeof AudioContext !== 'undefined' && 'audioWorklet' in AudioContext.prototype
}

function detectSharedArrayBuffer(): boolean {
  // Expected false on most Android TV browsers today (no COOP/COEP —
  // see backend/app/core/security_headers.py's own docstring for why
  // this app doesn't set those headers) — informational only, never a
  // hard requirement gate; see docs/architecture/04_API_GUIDELINES.md.
  return typeof SharedArrayBuffer !== 'undefined'
}

function detectMediaRecorder(): boolean {
  return typeof MediaRecorder !== 'undefined'
}

function detectOpus(mediaRecorderSupported: boolean): boolean {
  if (!mediaRecorderSupported) return false
  try {
    return MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
  } catch {
    return false
  }
}

// The canonical minimal WASM module used by the widely-referenced
// `wasm-feature-detect` package's own `simd()` probe: a single function
// returning a v128 constant, only valid to compile when the WASM SIMD
// proposal is supported. `WebAssembly.validate` compiles nothing and has
// no side effects — safe to call unconditionally. Unverified against a
// real browser in this environment (no browser runtime available while
// writing this) — same disclosed-gap treatment
// 051_Browser_Wake_Word's own ONNX pipeline code already got; flag for
// manual QA once a real browser is available.
const SIMD_PROBE_MODULE = new Uint8Array([
  0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0, 65, 0, 253, 15,
  253, 98, 11,
])

function detectWasmSimd(): boolean {
  if (typeof WebAssembly === 'undefined' || typeof WebAssembly.validate !== 'function') return false
  try {
    return WebAssembly.validate(SIMD_PROBE_MODULE)
  } catch {
    return false
  }
}

export function detectCapabilities(): DetectedCapabilities {
  const mediaRecorder = detectMediaRecorder()
  return {
    audioWorklet: detectAudioWorklet(),
    wasmSimd: detectWasmSimd(),
    sharedArrayBuffer: detectSharedArrayBuffer(),
    mediaRecorder,
    opus: detectOpus(mediaRecorder),
  }
}
