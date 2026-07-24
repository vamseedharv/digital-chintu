import clsx from 'clsx'
import { Loader2, Mic, Volume2, WifiOff } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { ConnectionState, VoiceState } from '../../api/useConversation'
import { useTranslation } from '../../i18n/useTranslation'

const STATE_ICON: Record<VoiceState, { icon: LucideIcon; className: string }> = {
  idle: { icon: Mic, className: 'text-slate-500 dark:text-slate-400' },
  listening: { icon: Mic, className: 'text-brand-600 dark:text-brand-400' },
  thinking: { icon: Loader2, className: 'text-brand-600 dark:text-brand-400' },
  speaking: { icon: Volume2, className: 'text-emerald-600 dark:text-emerald-400' },
}

export interface VoiceStateIndicatorProps {
  voiceState: VoiceState
  connectionState: ConnectionState
  liveMessage: string
}

// A single visible element carries the accessible name (role="status" +
// aria-live="polite"), same pattern HealthStatus/SettingsPage's save
// feedback already use — no separate visually-hidden live region needed,
// which would just double-announce the same text. `liveMessage` (from
// useConversation) already carries the right detail for every state —
// "Listening for your request.", "Heard: X. Thinking.", "Speaking: X",
// "No speech detected…", etc. — so it's shown verbatim rather than a
// generic per-state label that would hide that detail from sighted and
// screen-reader users alike.
export function VoiceStateIndicator({
  voiceState,
  connectionState,
  liveMessage,
}: VoiceStateIndicatorProps) {
  const { t } = useTranslation()
  const disconnected = connectionState !== 'open'
  const { icon: Icon, className } = disconnected
    ? { icon: WifiOff, className: 'text-slate-500 dark:text-slate-400' }
    : STATE_ICON[voiceState]

  return (
    <p
      role="status"
      aria-live="polite"
      className={clsx('flex items-center gap-2 text-sm', className)}
    >
      <Icon
        aria-hidden="true"
        className={clsx('h-5 w-5', !disconnected && voiceState === 'thinking' && 'animate-spin')}
      />
      {connectionState === 'connecting' ? t('conversation.status.connecting') : liveMessage}
    </p>
  )
}
