import clsx from 'clsx'
import { useConversation } from '../../api/useConversation'
import { useSettings } from '../../api/useSettings'
import { useTranslation } from '../../i18n/useTranslation'

type DotTone = 'ready' | 'busy' | 'offline'

const DOT_CLASSES: Record<DotTone, string> = {
  ready: 'bg-emerald-500 shadow-[0_0_8px_var(--color-emerald-500)]',
  busy: 'bg-brand-500 shadow-[0_0_8px_var(--color-brand-500)] dark:bg-brand-400',
  offline: 'bg-slate-400 dark:bg-slate-500',
}

// The pill's own border/glow, matching the dot's tone — the reference
// design's "READY — say Hey <name>" pill has a soft colored halo, not just
// a plain glass chip.
const PILL_CLASSES: Record<DotTone, string> = {
  ready: 'border-emerald-500/40 shadow-[0_0_20px_-8px_var(--color-emerald-500)] dark:border-emerald-400/40',
  busy: 'border-brand-500/40 shadow-[0_0_20px_-8px_var(--color-brand-500)] dark:border-brand-400/40',
  offline: 'border-slate-300 dark:border-slate-600',
}

// The Dashboard's at-a-glance voice-pipeline status — real data via the
// same useConversation() WebSocket hook ConversationPage already uses (only
// one of the two pages is ever mounted at a time, so there's no duplicate
// live connection) plus the effective wake phrase from useSettings(). Not
// a new backend endpoint or a fake status: every value shown here already
// exists and is already wired elsewhere in this app.
export function AssistantStatusPill() {
  const { t } = useTranslation()
  const { connectionState, voiceState } = useConversation()
  const { state } = useSettings()
  const wakeWord = state.kind === 'success' ? state.data.wake_word : null

  let label: string
  let tone: DotTone

  if (connectionState === 'connecting') {
    label = t('dashboard.status.connecting')
    tone = 'offline'
  } else if (connectionState === 'closed') {
    label = t('dashboard.status.disconnected')
    tone = 'offline'
  } else if (voiceState === 'listening') {
    label = t('dashboard.status.listening')
    tone = 'busy'
  } else if (voiceState === 'thinking') {
    label = t('dashboard.status.thinking')
    tone = 'busy'
  } else if (voiceState === 'speaking') {
    label = t('dashboard.status.speaking')
    tone = 'busy'
  } else {
    label = wakeWord
      ? t('dashboard.status.ready', { wakeWord })
      : t('dashboard.status.readyGeneric')
    tone = 'ready'
  }

  return (
    <span
      role="status"
      className={clsx(
        'glass inline-flex shrink-0 items-center gap-2 rounded-full px-4 py-2 text-sm font-medium text-slate-700 dark:text-slate-100',
        PILL_CLASSES[tone],
      )}
    >
      <span
        aria-hidden="true"
        className={clsx('h-2 w-2 shrink-0 animate-pulse rounded-full', DOT_CLASSES[tone])}
      />
      {label}
    </span>
  )
}
