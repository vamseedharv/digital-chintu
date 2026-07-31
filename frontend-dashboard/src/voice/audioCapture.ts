/** Browser microphone capture for 051_Browser_Wake_Word — `getUserMedia` +
 * `AudioContext` + an `AudioWorkletNode` (not the deprecated
 * `ScriptProcessorNode`), yielding fixed 1280-sample (80ms @ 16kHz mono)
 * `Int16Array` frames — the same frame contract the backend's
 * `WakeWordEngine.detect()` expects (see
 * backend/app/core/voice/engine.py), so the same preprocessing pipeline
 * (src/voice/wakeWordPipeline.ts) works whether frames come from here or
 * (in principle) anywhere else. */

export const SAMPLE_RATE_HZ = 16_000
const FRAME_MS = 80
export const FRAME_SAMPLES = (SAMPLE_RATE_HZ * FRAME_MS) / 1000

const WORKLET_MODULE_URL = '/audio/wake-word-processor.js'

export class MicrophoneUnavailable extends Error {}

export interface AudioCapture {
  frames: () => AsyncIterable<Int16Array>
  stop: () => Promise<void>
}

/** Requests microphone permission and starts capturing. Rejects with
 * `MicrophoneUnavailable` if permission is denied, no input device
 * exists, or the browser lacks `AudioWorklet` support — callers should
 * treat this the same way the backend treats `AudioUnavailable`: a
 * user-facing "can't listen right now" state, never a crash. */
export async function startMicrophoneCapture(): Promise<AudioCapture> {
  if (typeof AudioContext === 'undefined' || !('audioWorklet' in AudioContext.prototype)) {
    throw new MicrophoneUnavailable('this browser does not support AudioWorklet')
  }

  let stream: MediaStream
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
    })
  } catch (error) {
    throw new MicrophoneUnavailable(`microphone access denied or unavailable: ${String(error)}`)
  }

  const audioContext = new AudioContext({ sampleRate: SAMPLE_RATE_HZ })
  try {
    await audioContext.audioWorklet.addModule(WORKLET_MODULE_URL)
  } catch (error) {
    stream.getTracks().forEach((track) => track.stop())
    await audioContext.close()
    throw new MicrophoneUnavailable(`could not load the audio worklet: ${String(error)}`)
  }

  const source = audioContext.createMediaStreamSource(stream)
  const workletNode = new AudioWorkletNode(audioContext, 'wake-word-processor')

  const queue: Int16Array[] = []
  const waiters: Array<() => void> = []
  let stopped = false

  workletNode.port.onmessage = (event: MessageEvent<ArrayBuffer>) => {
    queue.push(new Int16Array(event.data))
    const waiter = waiters.shift()
    if (waiter) waiter()
  }

  // Deliberately never connected to audioContext.destination — this is a
  // capture-only pipeline, the mic must never be played back.
  source.connect(workletNode)

  async function* frames(): AsyncIterable<Int16Array> {
    while (!stopped) {
      const next = queue.shift()
      if (next) {
        yield next
        continue
      }
      await new Promise<void>((resolve) => waiters.push(resolve))
    }
  }

  async function stop(): Promise<void> {
    if (stopped) return
    stopped = true
    waiters.splice(0).forEach((resolve) => resolve())
    workletNode.port.onmessage = null
    workletNode.disconnect()
    source.disconnect()
    stream.getTracks().forEach((track) => track.stop())
    await audioContext.close()
  }

  return { frames, stop }
}
