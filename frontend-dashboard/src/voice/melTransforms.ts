/** Pure preprocessing math for 051_Browser_Wake_Word's client-side
 * detection pipeline — deliberately dependency-free (no onnxruntime-web,
 * no browser APIs) so it's unit-testable against small hand-computed
 * fixture arrays. Mirrors openWakeWord's own streaming feature pipeline
 * (traced from the installed Python package at
 * backend/.venv/Lib/site-packages/openwakeword/{model.py,utils.py} — see
 * docs/features/051_Browser_Wake_Word.md for the full trace). */

/** openWakeWord's own melspectrogram-to-feature transform — matches
 * Google's TF speech_embedding preprocessing (see
 * openwakeword/utils.py's `AudioFeatures._streaming_melspectrogram`). */
export function applyMelSpectrogramTransform(raw: Float32Array): Float32Array {
  const out = new Float32Array(raw.length)
  for (let i = 0; i < raw.length; i += 1) {
    out[i] = (raw[i] ?? 0) / 10 + 2
  }
  return out
}

/** Accumulates fixed-width rows (e.g. one mel-spectrogram frame, or one
 * embedding vector) and yields a flattened window of the most recent
 * `windowSize` rows once at least `step` new rows have arrived since the
 * last window was taken — mirrors openWakeWord's "every 8 new mel-frames,
 * feed a 76-frame window to the embedding model" cadence (`step=8`), and
 * with `step=1` also covers the classifier stage, which (per the Python
 * trace) scores on every new embedding row rather than a fixed cadence. */
export class RollingFrameBuffer {
  private rows: Float32Array[] = []
  private newRowsSinceLastWindow = 0
  private readonly windowSize: number
  private readonly step: number

  constructor(windowSize: number, step: number) {
    this.windowSize = windowSize
    this.step = step
  }

  push(row: Float32Array): void {
    this.rows.push(row)
    this.newRowsSinceLastWindow += 1
  }

  readyForWindow(): boolean {
    return this.rows.length >= this.windowSize && this.newRowsSinceLastWindow >= this.step
  }

  /** Returns the most recent `windowSize` rows, flattened row-major into
   * one Float32Array, and resets the new-rows counter. `maxBufferedRows`
   * bounds memory (mirrors openWakeWord's own 120-row `feature_buffer`
   * cap) — older rows beyond it are dropped. */
  takeWindow(maxBufferedRows: number): Float32Array {
    const window = this.rows.slice(-this.windowSize)
    this.newRowsSinceLastWindow = 0
    if (this.rows.length > maxBufferedRows) {
      this.rows = this.rows.slice(-maxBufferedRows)
    }
    const rowWidth = window[0]?.length ?? 0
    const flat = new Float32Array(window.length * rowWidth)
    window.forEach((row, i) => flat.set(row, i * rowWidth))
    return flat
  }

  get bufferedRowCount(): number {
    return this.rows.length
  }
}

/** Splits a flat `(frames * melBins)` melspectrogram output (as returned
 * by the ONNX model, batch dimension already stripped by the caller) into
 * individual `melBins`-wide rows. */
export function splitIntoMelFrames(flat: Float32Array, melBins: number): Float32Array[] {
  const frameCount = Math.floor(flat.length / melBins)
  const frames: Float32Array[] = []
  for (let i = 0; i < frameCount; i += 1) {
    frames.push(flat.subarray(i * melBins, (i + 1) * melBins))
  }
  return frames
}
