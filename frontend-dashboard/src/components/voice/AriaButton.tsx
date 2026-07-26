import { forwardRef } from 'react'
import type { ButtonHTMLAttributes } from 'react'
import clsx from 'clsx'
import { Spinner } from '../ui/Spinner'

export type AriaButtonVariant = 'primary' | 'ghost'

export interface AriaButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: AriaButtonVariant
  loading?: boolean
}

// The Aria-surface counterpart to ui/Button — accented with the active
// color theme's hue (--aria-h1) instead of the fixed brand-indigo palette,
// so it stays consistent whichever of the 6 color themes is selected. Used
// by Onboarding/Settings; ui/Button remains as-is for the plain-light
// error/404 pages.
export const AriaButton = forwardRef<HTMLButtonElement, AriaButtonProps>(function AriaButton(
  { variant = 'primary', loading = false, disabled, className, children, ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      disabled={disabled || loading}
      className={clsx(
        'inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-colors',
        'focus-visible:outline-none focus-visible:ring-2',
        'disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      style={
        variant === 'primary'
          ? {
              background: 'oklch(0.5 0.16 var(--aria-h1) / 0.7)',
              border: '1px solid oklch(0.65 0.18 var(--aria-h1) / 0.6)',
              color: 'oklch(0.97 0.01 90)',
            }
          : { color: 'var(--aria-muted0)' }
      }
      {...props}
    >
      {loading && <Spinner size="sm" />}
      {children}
    </button>
  )
})
