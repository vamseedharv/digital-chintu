import { useId } from 'react'
import type { InputHTMLAttributes } from 'react'
import clsx from 'clsx'

export interface RangeFieldProps extends Omit<
  InputHTMLAttributes<HTMLInputElement>,
  'id' | 'type'
> {
  label: string
  description?: string
  // A human-readable readout of the current value (e.g. "50%") shown next
  // to the label — a bare 0-1 float on its own isn't meaningful at a
  // glance, unlike TextField/SelectField's plain text values.
  valueLabel: string
}

export function RangeField({
  label,
  description,
  valueLabel,
  className,
  ...props
}: RangeFieldProps) {
  const id = useId()
  const descriptionId = description ? `${id}-description` : undefined

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-2">
        <label
          htmlFor={id}
          className="block text-sm font-medium text-slate-700 dark:text-slate-200"
        >
          {label}
        </label>
        <span className="text-sm text-slate-500 dark:text-slate-400">{valueLabel}</span>
      </div>
      {description && (
        <p id={descriptionId} className="text-xs text-slate-500 dark:text-slate-400">
          {description}
        </p>
      )}
      <input
        id={id}
        type="range"
        aria-describedby={descriptionId}
        className={clsx(
          'w-full accent-brand-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500',
          'dark:accent-brand-400',
          className,
        )}
        {...props}
      />
    </div>
  )
}
