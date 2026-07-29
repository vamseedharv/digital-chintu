import { apiGet } from './client'

export interface PluginInfo {
  slug: string
  name: string
  version: string
  enabled: boolean
}

// GET /api/v1/plugins is pre-existing, public, read-only metadata
// (010_Plugin_Framework) — the admin panel's own "Plugins" section
// reuses it directly rather than adding a new protected route; see
// docs/features/048_Admin_Panel.md's "Scope decision".
export function fetchPlugins(): Promise<PluginInfo[]> {
  return apiGet<PluginInfo[]>('/api/v1/plugins')
}
