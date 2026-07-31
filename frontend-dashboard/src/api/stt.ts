import { apiPostBinary } from './client'

export interface TranscribeResponse {
  text: string | null
}

/** Uploads a browser-captured utterance for transcription
 * (051_Browser_Wake_Word) — `pcm` must be raw PCM16 mono 16kHz bytes (see
 * src/voice/audioCapture.ts's frame contract), matching exactly what
 * POST /api/v1/stt/transcribe expects server-side. `model`/`confidence`
 * describe the browser's own wake-word detection that triggered this
 * capture. */
export function transcribeAudio(
  pcm: ArrayBuffer,
  options: { model: string | null; confidence: number },
): Promise<TranscribeResponse> {
  const params = new URLSearchParams()
  if (options.model !== null) {
    params.set('model', options.model)
  }
  params.set('confidence', String(options.confidence))
  return apiPostBinary<TranscribeResponse>(`/api/v1/stt/transcribe?${params.toString()}`, pcm)
}
