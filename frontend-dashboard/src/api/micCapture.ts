// Browser-side mic capture for push-to-talk, so "talk to Chintu" works
// from whatever device the dashboard is opened on (phone, another
// laptop, ...) instead of only the machine running the backend — see
// docs/features/014_Conversation_UI.md.

// Matches the backend's SAMPLE_RATE_HZ (backend/app/core/voice/audio.py)
// — openWakeWord/whisper.cpp's expected input format.
const TARGET_SAMPLE_RATE = 16_000

/**
 * `getUserMedia` only works in a "secure context" (HTTPS, or
 * localhost/127.0.0.1) — a phone opening `http://<lan-ip>:5173` (a
 * common self-hosted LAN setup with no TLS) will never get a mic
 * prompt. Callers should fall back to the server-side mic path
 * (POST /api/v1/wake-word/trigger) when this is false.
 */
export function isMicCaptureSupported(): boolean {
  // Boolean(...) matters here: window.isSecureContext is `undefined` (not
  // `false`) in some non-browser/test DOM implementations, which would
  // otherwise leak a falsy-but-not-boolean value out of this "boolean"
  // function.
  return Boolean(
    typeof window !== 'undefined' &&
      window.isSecureContext &&
      typeof navigator !== 'undefined' &&
      typeof navigator.mediaDevices?.getUserMedia === 'function' &&
      typeof MediaRecorder !== 'undefined' &&
      typeof AudioContext !== 'undefined',
  )
}

/** Resamples a recorded Blob (whatever codec the browser chose) to mono
 * 16kHz PCM16 via the browser's own native resampler (OfflineAudioContext
 * rendering at the target rate), not a hand-rolled one. */
async function resampleToPcm16(blob: Blob): Promise<ArrayBuffer> {
  const arrayBuffer = await blob.arrayBuffer()
  const audioContext = new AudioContext()
  let decoded: AudioBuffer
  try {
    decoded = await audioContext.decodeAudioData(arrayBuffer)
  } finally {
    await audioContext.close()
  }

  const targetLength = Math.max(1, Math.ceil(decoded.duration * TARGET_SAMPLE_RATE))
  const offlineContext = new OfflineAudioContext(1, targetLength, TARGET_SAMPLE_RATE)
  const source = offlineContext.createBufferSource()
  source.buffer = decoded
  source.connect(offlineContext.destination)
  source.start()
  const rendered = await offlineContext.startRendering()

  const floatSamples = rendered.getChannelData(0)
  const pcm16 = new Int16Array(floatSamples.length)
  for (let i = 0; i < floatSamples.length; i++) {
    const clamped = Math.max(-1, Math.min(1, floatSamples[i]))
    pcm16[i] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff
  }
  return pcm16.buffer
}

/** One push-to-talk recording session. `start()` requests mic
 * permission and begins recording; `stop()` ends it and resolves with
 * mono 16kHz PCM16 bytes ready to upload. */
export class MicRecorder {
  private constructor(
    private readonly stream: MediaStream,
    private readonly recorder: MediaRecorder,
    private readonly chunks: BlobPart[],
  ) {}

  static async start(): Promise<MicRecorder> {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    const recorder = new MediaRecorder(stream)
    const chunks: BlobPart[] = []
    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) chunks.push(event.data)
    }
    recorder.start()
    return new MicRecorder(stream, recorder, chunks)
  }

  async stop(): Promise<ArrayBuffer> {
    const blob = await new Promise<Blob>((resolve) => {
      this.recorder.onstop = () => resolve(new Blob(this.chunks, { type: this.recorder.mimeType }))
      this.recorder.stop()
    })
    this.stream.getTracks().forEach((track) => track.stop())
    return resampleToPcm16(blob)
  }
}
