// AudioWorkletProcessor for 051_Browser_Wake_Word — runs on the audio
// rendering thread, buffers incoming Float32 samples (mono, whatever rate
// the AudioContext was constructed with — see src/voice/audioCapture.ts,
// which requests 16kHz) into fixed 1280-sample (80ms @ 16kHz) chunks,
// converts each to 16-bit PCM, and posts it to the main thread. Must be a
// plain fetchable JS file (not TS-compiled) — Vite serves public/ verbatim.
const FRAME_SAMPLES = 1280

class WakeWordProcessor extends AudioWorkletProcessor {
  constructor() {
    super()
    this._buffer = new Float32Array(0)
  }

  process(inputs) {
    const input = inputs[0]
    const channel = input && input[0]
    if (!channel || channel.length === 0) {
      return true
    }

    const combined = new Float32Array(this._buffer.length + channel.length)
    combined.set(this._buffer)
    combined.set(channel, this._buffer.length)

    let offset = 0
    while (combined.length - offset >= FRAME_SAMPLES) {
      const frame = combined.subarray(offset, offset + FRAME_SAMPLES)
      const pcm16 = new Int16Array(FRAME_SAMPLES)
      for (let i = 0; i < FRAME_SAMPLES; i += 1) {
        const clamped = Math.max(-1, Math.min(1, frame[i]))
        pcm16[i] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff
      }
      this.port.postMessage(pcm16.buffer, [pcm16.buffer])
      offset += FRAME_SAMPLES
    }
    this._buffer = combined.slice(offset)

    return true
  }
}

registerProcessor('wake-word-processor', WakeWordProcessor)
