import { API_BASE_URL, ApiError, apiPatch } from './client'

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
  google_calendar_ics_url: string | null
  // UI feature toggle for the Aria dashboard redesign's on-page Photo Frame
  // panel/tile — mirrors wake_word_enabled/stt_enabled/tts_enabled's shape.
  photo_frame_enabled: boolean
  // 023_Weather: the configured location, e.g. "London,GB" — the API key
  // that pairs with it is deliberately not here (it's a Secret, set via
  // PUT/DELETE /api/v1/weather/api-key — see ../api/weather.ts — never a
  // plain Setting round-tripped through this endpoint).
  weather_location: string | null
  // 024_News: a user-supplied RSS/Atom feed URL — no paired Secret at
  // all, unlike weather_location's API key, since a feed URL isn't a
  // credential.
  news_feed_url: string | null
  // 041_Home_Assistant: the configured self-hosted instance's base URL,
  // e.g. "http://homeassistant.local:8123" — the long-lived access
  // token that pairs with it is deliberately not here (it's a Secret,
  // set via PUT/DELETE /api/v1/plugins/home-assistant/token — see
  // ../api/homeAssistant.ts — never a plain Setting round-tripped
  // through this endpoint), same split as weather_location/api_key.
  homeassistant_base_url: string | null
  // 030_Dynamic_UI: always the full, reconciled widget set — every known
  // widget id appears exactly once, in display order. See
  // backend/app/domain/dashboard_layout.py's DASHBOARD_WIDGET_IDS.
  dashboard_layout: DashboardLayoutItem[]
  // 051_Browser_Wake_Word: opt-in toggle for browser-side wake-word
  // detection — defaults to false, unlike wake_word_enabled/stt_enabled/
  // tts_enabled/photo_frame_enabled above (all default true), since it
  // uses the *viewer's* microphone and downloads WASM+ONNX assets.
  browser_wake_word_enabled: boolean
}

export interface DashboardLayoutItem {
  id: string
  visible: boolean
}

export interface SettingsUpdate {
  app_name?: string
  default_theme?: ThemePreference
  onboarding_complete?: boolean
  wake_word_enabled?: boolean
  browser_wake_word_enabled?: boolean
  stt_enabled?: boolean
  tts_enabled?: boolean
  tts_voice?: string
  wake_word_model?: WakeWordModel
  wake_word_sensitivity?: number
  stt_model?: SttModel
  default_language?: string
  // Unlike every other field here, `null` is a real, intentional value —
  // "clear the configured feed" — not "leave unchanged" (that's simply
  // omitting the key). Mirrors the backend's own
  // `_google_calendar_ics_url_from_body`'s model_fields_set check; see
  // backend/app/api/v1/endpoints/settings.py.
  google_calendar_ics_url?: string | null
  photo_frame_enabled?: boolean
  // Same clearable-to-`null` shape as google_calendar_ics_url above.
  weather_location?: string | null
  news_feed_url?: string | null
  // Same clearable-to-`null` shape as weather_location/news_feed_url above.
  homeassistant_base_url?: string | null
  // Omitted (or explicit null) means "leave unchanged" — there's no
  // clearable/disabled state for a layout, only "reset to default",
  // achieved by submitting the full default set back, not a sentinel.
  dashboard_layout?: DashboardLayoutItem[] | null
}

// Not the shared apiGet helper — 037_User_Profiles's GET /api/v1/settings
// now optionally overlays the current household member's own personal
// overrides (theme/tts_voice/default_language) on top of the household
// defaults when a user session is present, so this request needs
// `credentials: 'include'` to actually send that session cookie across
// the frontend's :5173 <-> backend's :8000 origin split (same reasoning
// api/admin.ts's own adminFetch already established). Harmless when no
// one is logged in — there's simply no cookie to send.
export async function fetchSettings(): Promise<SettingsResponse> {
  const response = await fetch(`${API_BASE_URL}/api/v1/settings`, { credentials: 'include' })
  if (!response.ok) {
    throw new ApiError('Request to /api/v1/settings failed', response.status)
  }
  return (await response.json()) as SettingsResponse
}

export function updateSettings(update: SettingsUpdate): Promise<SettingsResponse> {
  return apiPatch<SettingsResponse>('/api/v1/settings', update)
}
