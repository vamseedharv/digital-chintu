import { apiGet, apiPatch } from './client'

export type ThemePreference = 'light' | 'dark' | 'system'

// The four pretrained openWakeWord models available today — see
// backend/app/core/config.py's WakeWordModel and
// docs/architecture/07_DEPLOYMENT.md's "Wake phrase vs. acoustic model".
export type WakeWordModel = 'alexa' | 'hey_mycroft' | 'hey_jarvis' | 'hey_rhasspy'

// A curated subset of whisper.cpp's model catalog — see
// backend/app/core/config.py's SttModel.
export type SttModel = 'tiny' | 'tiny.en' | 'base' | 'base.en' | 'small' | 'small.en'

export interface SettingsResponse {
  app_name: string
  default_theme: ThemePreference
  onboarding_complete: boolean
  // Read-only — derived from app_name, not independently settable. See
  // docs/features/011_Wake_Word.md.
  wake_word: string
  wake_word_enabled: boolean
  stt_enabled: boolean
  tts_enabled: boolean
  tts_voice: string
  wake_word_model: WakeWordModel
  wake_word_sensitivity: number
  stt_model: SttModel
  default_language: string
  // UI feature toggle for the Aria dashboard redesign's on-page Photo Frame
  // panel/tile — mirrors wake_word_enabled/stt_enabled/tts_enabled's shape.
  photo_frame_enabled: boolean
}

export interface SettingsUpdate {
  app_name?: string
  default_theme?: ThemePreference
  onboarding_complete?: boolean
  wake_word_enabled?: boolean
  stt_enabled?: boolean
  tts_enabled?: boolean
  tts_voice?: string
  wake_word_model?: WakeWordModel
  wake_word_sensitivity?: number
  stt_model?: SttModel
  default_language?: string
  photo_frame_enabled?: boolean
}

export function fetchSettings(): Promise<SettingsResponse> {
  return apiGet<SettingsResponse>('/api/v1/settings')
}

export function updateSettings(update: SettingsUpdate): Promise<SettingsResponse> {
  return apiPatch<SettingsResponse>('/api/v1/settings', update)
}
