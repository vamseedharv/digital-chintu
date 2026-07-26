import clsx from 'clsx'

export type ButtonVariant = 'primary' | 'secondary' | 'ghost'
export type ButtonSize = 'sm' | 'md' | 'lg'

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  // A solid (not translucent) fill, unlike the glow-only theme-accent-1-*
  // utilities in index.css — a button needs real background contrast for
  // its white text, so this computes its own opaque oklch color from the
  // same --theme-h1 hue var rather than reusing those utilities directly.
  primary:
    'bg-[oklch(0.55_0.18_var(--theme-h1))] text-white shadow-[0_0_20px_-6px_oklch(0.55_0.18_var(--theme-h1)/0.6)] hover:bg-[oklch(0.48_0.19_var(--theme-h1))] hover:shadow-[0_0_24px_-4px_oklch(0.55_0.18_var(--theme-h1)/0.7)] dark:bg-[oklch(0.62_0.16_var(--theme-h1))] dark:hover:bg-[oklch(0.68_0.15_var(--theme-h1))]',
  secondary:
    'border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 dark:border-brand-400/30 dark:bg-slate-800/80 dark:text-slate-200 dark:hover:bg-slate-700',
  ghost: 'text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800',
}

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: 'px-3 py-1.5 text-sm',
  md: 'px-4 py-2 text-sm',
  lg: 'px-5 py-2.5 text-base',
}

/** Shared styling for anything that should look like a Button — including
 * non-<button> elements such as react-router's <Link> (see LinkButton) —
 * so there is exactly one place to change the button look, not one per
 * consumer. */
export function buttonClasses(options: {
  variant?: ButtonVariant
  size?: ButtonSize
  className?: string
}): string {
  const { variant = 'primary', size = 'md', className } = options
  return clsx(
    'inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-colors',
    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900',
    'disabled:cursor-not-allowed disabled:opacity-50',
    VARIANT_CLASSES[variant],
    SIZE_CLASSES[size],
    className,
  )
}
