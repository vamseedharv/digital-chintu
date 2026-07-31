/** Runs openWakeWord's 3-stage detection pipeline (melspectrogram ->
 * embedding -> classifier) entirely client-side via onnxruntime-web,
 * against the *same* ONNX model files the backend's own `WakeWordEngine`
 * would load (served by GET /api/v1/wake-word/models/{key} — see
 * src/api/wakeWordModels.ts) — see
 * backend/app/core/voice/engine.py and docs/features/051_Browser_Wake_Word.md
 * for the traced Python reference behavior this mirrors.
 *
 * Deliberately forces single-threaded WASM (`numThreads = 1`) rather than
 * adding COOP/COEP headers for `SharedArrayBuffer` — see
 * backend/app/core/security_headers.py's module docstring for why that
 * tradeoff was made. A 3-model run every ~640ms (once per 8 new
 * mel-frames) is comfortably real-time single-threaded.
 *
 * Tensor names/shapes ('input'/'input_1', (1,76,32,1), (1,16,96)) are
 * taken directly from the traced Python source, not guessed — but unlike
 * the Python engine, this has never been run against a real browser +
 * real downloaded model files (no such environment was available while
 * writing this), so empirical verification during manual QA is expected
 * to be needed; see the feature doc's Testing section. */

import * as ort from 'onnxruntime-web'
import { applyMelSpectrogramTransform, RollingFrameBuffer, splitIntoMelFrames } from './melTransforms'

ort.env.wasm.wasmPaths = '/ort/'
ort.env.wasm.numThreads = 1

const MEL_BINS = 32
const EMBEDDING_WINDOW_FRAMES = 76
const EMBEDDING_STEP_FRAMES = 8
const EMBEDDING_DIM = 96
// openWakeWord's own classifier models read the last 16 embedding rows
// (see the Python trace) — not read dynamically from the ONNX session,
// since onnxruntime-web doesn't reliably expose static input shapes
// before the first real inference call across all execution providers.
const CLASSIFIER_INPUT_ROWS = 16
const MAX_BUFFERED_ROWS = 120

export interface WakeWordModelUrls {
  melspectrogram: string
  embedding: string
  classifier: string
}

export interface WakeWordDetection {
  model: string
  confidence: number
}

function firstOutputTensor(outputs: ort.InferenceSession.OnnxValueMapType): ort.Tensor {
  const value = Object.values(outputs)[0]
  if (!value || !('data' in value)) {
    throw new Error('ONNX model produced no output tensor')
  }
  return value as ort.Tensor
}

export class WakeWordPipeline {
  private readonly melBuffer = new RollingFrameBuffer(EMBEDDING_WINDOW_FRAMES, EMBEDDING_STEP_FRAMES)
  private readonly featureBuffer = new RollingFrameBuffer(CLASSIFIER_INPUT_ROWS, 1)
  private disposed = false
  private readonly melspecSession: ort.InferenceSession
  private readonly embeddingSession: ort.InferenceSession
  private readonly classifierSession: ort.InferenceSession
  private readonly modelName: string
  private readonly sensitivity: number

  private constructor(
    melspecSession: ort.InferenceSession,
    embeddingSession: ort.InferenceSession,
    classifierSession: ort.InferenceSession,
    modelName: string,
    sensitivity: number,
  ) {
    this.melspecSession = melspecSession
    this.embeddingSession = embeddingSession
    this.classifierSession = classifierSession
    this.modelName = modelName
    this.sensitivity = sensitivity
  }

  static async load(
    modelUrls: WakeWordModelUrls,
    modelName: string,
    sensitivity: number,
  ): Promise<WakeWordPipeline> {
    const [melspecSession, embeddingSession, classifierSession] = await Promise.all([
      ort.InferenceSession.create(modelUrls.melspectrogram, { executionProviders: ['wasm'] }),
      ort.InferenceSession.create(modelUrls.embedding, { executionProviders: ['wasm'] }),
      ort.InferenceSession.create(modelUrls.classifier, { executionProviders: ['wasm'] }),
    ])
    return new WakeWordPipeline(melspecSession, embeddingSession, classifierSession, modelName, sensitivity)
  }

  /** Feeds one 1280-sample (80ms) PCM16 frame through the pipeline (see
   * src/voice/audioCapture.ts's frame contract). Returns a detection if
   * the classifier score crosses `sensitivity` for this frame, else
   * `null` — mirrors `WakeWordEngine.detect()`'s per-frame contract on
   * the backend, one detection at a time rather than a batch. */
  async processFrame(frame: Int16Array): Promise<WakeWordDetection | null> {
    const melInput = new ort.Tensor('int16', frame, [1, frame.length])
    const melOutputs = await this.melspecSession.run({ input: melInput })
    const melTensor = firstOutputTensor(melOutputs)
    const melFrames = splitIntoMelFrames(melTensor.data as Float32Array, MEL_BINS)

    let detection: WakeWordDetection | null = null
    for (const rawRow of melFrames) {
      const transformed = applyMelSpectrogramTransform(rawRow)
      this.melBuffer.push(transformed)
      if (!this.melBuffer.readyForWindow()) continue

      const melWindow = this.melBuffer.takeWindow(MAX_BUFFERED_ROWS)
      const embeddingInput = new ort.Tensor('float32', melWindow, [
        1,
        EMBEDDING_WINDOW_FRAMES,
        MEL_BINS,
        1,
      ])
      const embeddingOutputs = await this.embeddingSession.run({ input_1: embeddingInput })
      const embeddingRow = firstOutputTensor(embeddingOutputs).data as Float32Array

      this.featureBuffer.push(embeddingRow)
      if (!this.featureBuffer.readyForWindow()) continue

      const classifierWindow = this.featureBuffer.takeWindow(MAX_BUFFERED_ROWS)
      const classifierInputName = this.classifierSession.inputNames[0] ?? 'input'
      const classifierInput = new ort.Tensor('float32', classifierWindow, [
        1,
        CLASSIFIER_INPUT_ROWS,
        EMBEDDING_DIM,
      ])
      const classifierOutputs = await this.classifierSession.run({
        [classifierInputName]: classifierInput,
      })
      const score = (firstOutputTensor(classifierOutputs).data as Float32Array)[0] ?? 0

      if (score >= this.sensitivity) {
        detection = { model: this.modelName, confidence: score }
      }
    }
    return detection
  }

  async dispose(): Promise<void> {
    if (this.disposed) return
    this.disposed = true
    await Promise.all([
      this.melspecSession.release(),
      this.embeddingSession.release(),
      this.classifierSession.release(),
    ])
  }
}
