// Pure computation for the Aria voice-surface visual system: a named color
// theme + glow intensity + motion energy resolve to a flat set of CSS custom
// properties (hue pair, glow/border alpha, animation-speed multiplier, and
// light/dark-aware surface colors) that voice/* components consume via
// inline style. Kept framework-free so it's trivially testable and shared
// between AppearanceProvider (which applies it) and anything that needs to
// read it without a provider (e.g. a future Smart Display client).

export type ColorTheme =
  | 'Aurora Violet'
  | 'Sunset Amber'
  | 'Emerald Ocean'
  | 'Rose Nebula'
  | 'Cyber Lime'
  | 'Midnight Sapphire'

export type GlowIntensity = 'Subtle' | 'Balanced' | 'Neon'
export type MotionEnergy = 'Calm' | 'Dynamic'

export const COLOR_THEMES: ColorTheme[] = [
  'Aurora Violet',
  'Sunset Amber',
  'Emerald Ocean',
  'Rose Nebula',
  'Cyber Lime',
  'Midnight Sapphire',
]

export const GLOW_INTENSITIES: GlowIntensity[] = ['Subtle', 'Balanced', 'Neon']
export const MOTION_ENERGIES: MotionEnergy[] = ['Calm', 'Dynamic']

// Each theme's [primary, secondary] accent hex — only their hue is used
// (see hexToHue below); saturation/lightness always come from the oklch()
// tokens computed in voiceSurfaceVars so every theme stays legible in both
// light and dark mode.
const THEME_ACCENTS: Record<ColorTheme, [string, string]> = {
  'Aurora Violet': ['#7c6cff', '#22d3ee'],
  'Sunset Amber': ['#f59e0b', '#fb7185'],
  'Emerald Ocean': ['#34d399', '#38bdf8'],
  'Rose Nebula': ['#f472b6', '#a78bfa'],
  'Cyber Lime': ['#a3e635', '#22d3ee'],
  'Midnight Sapphire': ['#6366f1', '#818cf8'],
}

const GLOW_ALPHA: Record<GlowIntensity, number> = { Subtle: 0.18, Balanced: 0.35, Neon: 0.65 }
const BORDER_ALPHA: Record<GlowIntensity, number> = { Subtle: 0.2, Balanced: 0.35, Neon: 0.55 }

function hexToHue(hex: string): number {
  const c = hex.replace('#', '')
  const r = parseInt(c.substring(0, 2), 16) / 255
  const g = parseInt(c.substring(2, 4), 16) / 255
  const b = parseInt(c.substring(4, 6), 16) / 255
  const max = Math.max(r, g, b)
  const min = Math.min(r, g, b)
  const d = max - min
  if (d === 0) return 0
  let h: number
  if (max === r) h = ((g - b) / d) % 6
  else if (max === g) h = (b - r) / d + 2
  else h = (r - g) / d + 4
  h *= 60
  if (h < 0) h += 360
  return Math.round(h)
}

export interface AriaSurfaceVars {
  '--aria-h1': string
  '--aria-h2': string
  '--aria-glow-a': string
  '--aria-border-a': string
  '--aria-motion': string
  '--aria-bg0': string
  '--aria-text0': string
  '--aria-muted0': string
  '--aria-card0': string
  '--aria-header0': string
  '--aria-grid0': string
}

// `isDark` mirrors the app's existing ThemeContext (light/dark), not a
// third independent mode — the Aria surface always follows the same
// light/dark choice as the rest of the dashboard.
export function computeAriaSurfaceVars(
  colorTheme: ColorTheme,
  glowIntensity: GlowIntensity,
  motionEnergy: MotionEnergy,
  isDark: boolean,
): AriaSurfaceVars {
  const [primaryHex, secondaryHex] = THEME_ACCENTS[colorTheme]
  const h1 = hexToHue(primaryHex)
  const h2 = hexToHue(secondaryHex)
  const glowAlpha = GLOW_ALPHA[glowIntensity]
  const borderAlpha = BORDER_ALPHA[glowIntensity]
  // Calm = slower (higher multiplier on base durations), Dynamic = brisker —
  // matches the original design's aM constant exactly.
  const motion = motionEnergy === 'Calm' ? 1.7 : 0.85

  return {
    '--aria-h1': String(h1),
    '--aria-h2': String(h2),
    '--aria-glow-a': String(glowAlpha),
    '--aria-border-a': String(borderAlpha),
    '--aria-motion': String(motion),
    '--aria-bg0': isDark ? 'oklch(0.12 0.015 265)' : 'oklch(0.97 0.008 90)',
    '--aria-text0': isDark ? 'oklch(0.96 0.01 90)' : 'oklch(0.22 0.02 265)',
    '--aria-muted0': isDark ? 'oklch(0.65 0.02 90)' : 'oklch(0.42 0.02 265)',
    '--aria-card0': isDark ? 'oklch(0.19 0.025 265 / 0.6)' : 'oklch(0.99 0.005 90 / 0.75)',
    '--aria-header0': isDark ? 'oklch(0.15 0.02 265 / 0.7)' : 'oklch(0.99 0.005 90 / 0.75)',
    '--aria-grid0': isDark ? 'oklch(1 0 0 / 0.025)' : 'oklch(0 0 0 / 0.035)',
  }
}
