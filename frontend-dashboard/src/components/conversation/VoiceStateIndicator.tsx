import clsx from 'clsx'
import { Loader2, Mic, Volume2, WifiOff } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { ConnectionState, VoiceState } from '../../api/useConversation'

const STATE_CONTENT: Record<VoiceState, { label: string; icon: LucideIcon; className: string }> = {
  idle: { label: 'Ready', icon: Mic, className: 'text-slate-500 dark:text-slate-400' },
  listening: {
    label: 'Listening…',
    icon: Mic,
    className: 'text-brand-600 dark:text-brand-400',
  },
  thinking: {
    label: 'Thinking…',
    icon: Loader2,
    className: 'text-brand-600 dark:text-brand-400',
  },
  speaking: {
    label: 'Speaking…',
    icon: Volume2,
    className: 'text-emerald-600 dark:text-emerald-400',
  },
}

export interface VoiceStateIndicatorProps {
  voiceState: VoiceState
  connectionState: ConnectionState
  liveMessage: string
}

// A single visible element carries the accessible name (role="status" +
// aria-live="polite"), same pattern HealthStatus/SettingsPage's save
// feedback already use — no separate visually-hidden live region needed,
// which would just double-announce the same text.
export function VoiceStateIndicator({
  voiceState,
  connectionState,
  liveMessage,
}: VoiceStateIndicatorProps) {
  if (connectionState !== 'open') {
    return (
      <p
        role="status"
        aria-live="polite"
        className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400"
      >
        <WifiOff aria-hidden="true" className="h-5 w-5" />
        {connectionState === 'connecting' ? 'Connecting…' : liveMessage}
      </p>
    )
  }

  const { label, icon: Icon, className } = STATE_CONTENT[voiceState]

  return (
    <p
      role="status"
      aria-live="polite"
      className={clsx('flex items-center gap-2 text-sm', className)}
    >
      <Icon
        aria-hidden="true"
        className={clsx('h-5 w-5', voiceState === 'thinking' && 'animate-spin')}
      />
      {label}
    </p>
  )
}
