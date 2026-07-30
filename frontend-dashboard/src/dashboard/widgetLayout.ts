import type { DashboardLayoutItem } from '../api/settings'
import type { TranslationKey } from '../i18n/translations'

// Mirrors backend/app/domain/dashboard_layout.py's DASHBOARD_WIDGET_IDS
// exactly (same ids, same order) — this is the frontend's own copy of
// that same fixed set, since the backend intentionally stays UI-copy-free
// (it only ever hands back {id, visible} pairs, never a label). The Photo
// Frame panel is deliberately excluded — see that module's own comment.
// "files" was appended by 035_File_Manager. "home_assistant" was
// appended by 041_Home_Assistant — the first widget contributed by a
// plugin (plugins/home-assistant), not a core feature.
export const DASHBOARD_WIDGET_IDS = [
  'health',
  'search',
  'weather',
  'reminders',
  'alarms',
  'todo',
  'shopping',
  'notes',
  'calendar',
  'news',
  'spotify',
  'youtube',
  'now_playing',
  'quick_actions',
  'files',
  'home_assistant',
] as const

export type DashboardWidgetId = (typeof DASHBOARD_WIDGET_IDS)[number]

// What the Dashboard renders before GET /api/v1/settings resolves (or if
// it fails) — every widget, in the original fixed order, all visible —
// the exact same shape backend/app/domain/dashboard_layout.py's
// `default_dashboard_layout()` returns, so there's no first-paint flash
// once the real settings arrive for a user who never customized anything.
export const DEFAULT_DASHBOARD_LAYOUT: DashboardLayoutItem[] = DASHBOARD_WIDGET_IDS.map((id) => ({
  id,
  visible: true,
}))

// Each widget's i18n title key, reused from its own already-existing
// WidgetCard title — the layout editor's per-widget label is never a
// second, separately-maintained copy of that same string.
export const WIDGET_TITLE_KEY: Record<DashboardWidgetId, TranslationKey> = {
  health: 'health.title',
  search: 'dashboard.search.title',
  weather: 'dashboard.weather.title',
  reminders: 'dashboard.reminders.title',
  alarms: 'dashboard.alarms.title',
  todo: 'dashboard.todo.title',
  shopping: 'dashboard.shopping.title',
  notes: 'dashboard.notes.title',
  calendar: 'dashboard.calendar.title',
  news: 'dashboard.news.title',
  spotify: 'dashboard.spotify.title',
  youtube: 'dashboard.youtube.title',
  now_playing: 'dashboard.nowPlaying.title',
  quick_actions: 'dashboard.quickActions.title',
  files: 'dashboard.files.title',
  home_assistant: 'dashboard.homeAssistant.title',
}

export function isDashboardWidgetId(value: string): value is DashboardWidgetId {
  return (DASHBOARD_WIDGET_IDS as readonly string[]).includes(value)
}
