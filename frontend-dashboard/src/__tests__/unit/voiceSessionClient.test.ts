import { describe, expect, it } from 'vitest'
import { buildCapabilityReportMessage } from '../../voice/voiceSessionClient'
import type { DetectedCapabilities } from '../../voice/capabilities'

const CAPABILITIES: DetectedCapabilities = {
  audioWorklet: true,
  wasmSimd: true,
  sharedArrayBuffer: false,
  mediaRecorder: true,
  opus: true,
}

describe('buildCapabilityReportMessage', () => {
  it('matches the documented wire shape, wants_private defaulting to false', () => {
    const message = buildCapabilityReportMessage(CAPABILITIES)

    expect(message).toEqual({
      v: 1,
      type: 'capability_report',
      audio_worklet: true,
      wasm_simd: true,
      shared_array_buffer: false,
      media_recorder: true,
      opus: true,
      wants_private: false,
    })
  })

  it('carries wants_private through when explicitly requested', () => {
    const message = buildCapabilityReportMessage(CAPABILITIES, true)

    expect(message.wants_private).toBe(true)
  })
})
