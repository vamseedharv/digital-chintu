import { afterEach, describe, expect, it, vi } from 'vitest'
import { detectCapabilities } from '../../voice/capabilities'

describe('detectCapabilities', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('reports audioWorklet false when AudioContext is unavailable (jsdom default)', () => {
    const result = detectCapabilities()

    expect(result.audioWorklet).toBe(false)
  })

  it('reports audioWorklet true when AudioContext.prototype has audioWorklet', () => {
    class FakeAudioContext {}
    Object.defineProperty(FakeAudioContext.prototype, 'audioWorklet', { value: {} })
    vi.stubGlobal('AudioContext', FakeAudioContext)

    const result = detectCapabilities()

    expect(result.audioWorklet).toBe(true)
  })

  it('reports mediaRecorder/opus false when MediaRecorder is unavailable', () => {
    const result = detectCapabilities()

    expect(result.mediaRecorder).toBe(false)
    expect(result.opus).toBe(false)
  })

  it('reports opus based on MediaRecorder.isTypeSupported when available', () => {
    class FakeMediaRecorder {
      static isTypeSupported = vi.fn(() => true)
    }
    vi.stubGlobal('MediaRecorder', FakeMediaRecorder)

    const result = detectCapabilities()

    expect(result.mediaRecorder).toBe(true)
    expect(result.opus).toBe(true)
    expect(FakeMediaRecorder.isTypeSupported).toHaveBeenCalledWith('audio/webm;codecs=opus')
  })

  it('never throws when WebAssembly.validate itself throws', () => {
    vi.stubGlobal('WebAssembly', {
      validate: () => {
        throw new Error('boom')
      },
    })

    expect(() => detectCapabilities()).not.toThrow()
    expect(detectCapabilities().wasmSimd).toBe(false)
  })
})
