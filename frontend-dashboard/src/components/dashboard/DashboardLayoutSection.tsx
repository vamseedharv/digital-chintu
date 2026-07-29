import { Reorder, useDragControls } from 'framer-motion'
import { Eye, EyeOff, GripVertical } from 'lucide-react'
import { memo } from 'react'
import type { PointerEvent as ReactPointerEvent } from 'react'
import type { DashboardLayoutItem } from '../../api/settings'
import { isDashboardWidgetId, WIDGET_TITLE_KEY } from '../../dashboard/widgetLayout'
import { useTranslation } from '../../i18n/useTranslation'

interface DashboardLayoutRowProps {
  item: DashboardLayoutItem
  label: string
  onToggleVisible: () => void
}

// Drag reordering is scoped to the grip handle, not the whole row — the
// row also has a visibility-toggle button, and Reorder.Item's default
// "the whole element starts a drag" behavior would swallow that button's
// own clicks. `dragListener={false}` + a per-row `useDragControls()`
// handle, manually started on the grip's pointerdown, is Framer Motion's
// own documented pattern for exactly this "drag handle" case.
function DashboardLayoutRow({ item, label, onToggleVisible }: DashboardLayoutRowProps) {
  const { t } = useTranslation()
  const dragControls = useDragControls()

  return (
    <Reorder.Item
      value={item}
      dragListener={false}
      dragControls={dragControls}
      className="flex items-center gap-3 rounded-xl px-3 py-2.5"
      style={{ background: 'oklch(0.24 0.03 var(--aria-h1) / 0.35)' }}
    >
      <button
        type="button"
        onPointerDown={(event: ReactPointerEvent) => dragControls.start(event)}
        aria-label={t('settings.dashboardLayout.dragHandle', { title: label })}
        className="cursor-grab text-slate-400 active:cursor-grabbing"
        style={{ color: 'var(--aria-muted0)', touchAction: 'none' }}
      >
        <GripVertical className="h-4 w-4" aria-hidden="true" />
      </button>

      <span className="flex-1 text-sm font-medium" style={{ color: 'var(--aria-text0)' }}>
        {label}
      </span>

      <button
        type="button"
        onClick={onToggleVisible}
        aria-pressed={item.visible}
        aria-label={
          item.visible
            ? t('settings.dashboardLayout.hide', { title: label })
            : t('settings.dashboardLayout.show', { title: label })
        }
        style={{ color: item.visible ? 'oklch(0.75 0.14 155)' : 'var(--aria-muted0)' }}
      >
        {item.visible ? (
          <Eye className="h-4 w-4" aria-hidden="true" />
        ) : (
          <EyeOff className="h-4 w-4" aria-hidden="true" />
        )}
      </button>
    </Reorder.Item>
  )
}

interface DashboardLayoutSectionProps {
  value: DashboardLayoutItem[]
  onChange: (next: DashboardLayoutItem[]) => void
}

// 030_Dynamic_UI: the drag-reorder + show/hide editor for the Dashboard's
// widget grid. Uses framer-motion's own Reorder.Group/Item (already a
// dependency — MotionConfig/Card/etc. — rather than adding a dedicated
// drag-and-drop library for this one control). Purely a controlled
// component: every change (reorder or visibility toggle) just calls
// `onChange` with a new array — SettingsPage owns the actual draft state
// and only persists it when the surrounding form's Save button is
// clicked, the same batched-save behavior every other setting on this
// page already has (no auto-save-on-drag).
//
// Wrapped in `memo`: SettingsPage re-renders on every keystroke of every
// other field on the page (each is its own piece of draft state), and
// this section's 14 Reorder.Items are comparatively expensive to
// reconcile — without memoizing, an unrelated field's keystroke was
// measurably slowing down the same commit, which is more than just a
// performance nicety in a form where several tests type multi-character
// values in one go.
function DashboardLayoutSectionImpl({ value, onChange }: DashboardLayoutSectionProps) {
  const { t } = useTranslation()

  return (
    <div
      className="py-5"
      style={{ borderBottom: '1px solid oklch(0.4 0.06 var(--aria-h1) / 0.25)' }}
    >
      <div className="mb-3">
        <div className="text-base font-semibold" style={{ color: 'var(--aria-text0)' }}>
          {t('settings.dashboardLayout.label')}
        </div>
        <div className="mt-0.5 text-[13px]" style={{ color: 'var(--aria-muted0)' }}>
          {t('settings.dashboardLayout.description')}
        </div>
      </div>

      <Reorder.Group
        axis="y"
        values={value}
        onReorder={onChange}
        aria-label={t('settings.dashboardLayout.label')}
        className="space-y-1.5"
      >
        {value.map((item) => (
          <DashboardLayoutRow
            key={item.id}
            item={item}
            label={isDashboardWidgetId(item.id) ? t(WIDGET_TITLE_KEY[item.id]) : item.id}
            onToggleVisible={() =>
              onChange(
                value.map((entry) =>
                  entry.id === item.id ? { ...entry, visible: !entry.visible } : entry,
                ),
              )
            }
          />
        ))}
      </Reorder.Group>
    </div>
  )
}

export const DashboardLayoutSection = memo(DashboardLayoutSectionImpl)
