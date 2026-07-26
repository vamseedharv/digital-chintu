import { useId } from 'react'
import type { InputHTMLAttributes } from 'react'
import clsx from 'clsx'

export interface AriaTextFieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'id'> {
  label: string
  description?: string
}

// A dark-glass-styled text input for the Onboarding/Settings screens living
// inside a VoiceSurface — ui/TextField's white/slate scheme doesn't fit the
// Aria surface's transparent, --aria-*-driven background, and Tailwind
// utility specificity makes overriding its baked-in colors via className
// unreliable, so this is a small parallel component instead.
export function AriaTextField({ label, description, className, ...props }: AriaTextFieldProps) {
  const id = useId()
  const descriptionId = description ? `${id}-description` : undefined

  return (
    <div className="space-y-1.5 text-left">
      <label htmlFor={id} className="block text-sm font-medium" style={{ color: 'var(--aria-text0)' }}>
        {label}
      </label>
      {description && (
        <p id={descriptionId} className="text-xs" style={{ color: 'var(--aria-muted0)' }}>
          {description}
        </p>
      )}
      <input
        id={id}
        aria-describedby={descriptionId}
        className={clsx(
          'w-full rounded-lg px-3 py-2 text-sm shadow-sm transition-colors focus-visible:outline-none',
          className,
        )}
        style={{
          background: 'oklch(0.2 0.02 265 / 0.4)',
          border: '1px solid oklch(0.4 0.06 var(--aria-h1) / 0.4)',
          color: 'var(--aria-text0)',
        }}
        {...props}
      />
    </div>
  )
}
