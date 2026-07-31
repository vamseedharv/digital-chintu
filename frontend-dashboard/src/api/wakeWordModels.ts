import { API_BASE_URL } from './client'

/** URLs for the three ONNX model files a browser needs to run wake-word
 * detection locally (051_Browser_Wake_Word) — served by the backend from
 * its own openWakeWord installation (GET /api/v1/wake-word/models/{key},
 * see backend/app/api/v1/endpoints/wake_word.py), not bundled into this
 * app or fetched from a third party. `onnxruntime-web`'s
 * `InferenceSession.create()` fetches these URLs itself. */
export function wakeWordModelUrls(modelName: string): {
  melspectrogram: string
  embedding: string
  classifier: string
} {
  const model = encodeURIComponent(modelName)
  return {
    melspectrogram: `${API_BASE_URL}/api/v1/wake-word/models/melspectrogram`,
    embedding: `${API_BASE_URL}/api/v1/wake-word/models/embedding`,
    classifier: `${API_BASE_URL}/api/v1/wake-word/models/classifier?model=${model}`,
  }
}
