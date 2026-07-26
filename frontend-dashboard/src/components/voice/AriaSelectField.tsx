import { useId } from 'react'
import type { SelectHTMLAttributes } from 'react'
import clsx from 'clsx'

export interface AriaSelectOption {
  value: string
  label: string
}

export interface AriaSelectFieldProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'id'> {
  label: string
  description?: string
  options: AriaSelectOption[]
}

// The Aria-surface counterpart to ui/SelectField — see AriaTextField.tsx for
// why this is a separate component rather than a className override.
export function AriaSelectField({
  label,
  description,
  options,
  className,
  ...props
}: AriaSelectFieldProps) {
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
      <select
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
      >
        {options.map((option) => (
          <option key={option.value} value={option.value} style={{ color: 'black' }}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  )
}
