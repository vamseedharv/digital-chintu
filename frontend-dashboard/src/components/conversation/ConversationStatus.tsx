import clsx from 'clsx'
import { Loader2, Mic, Volume2 } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Text } from '../ui/Text'
import type { PipelineState } from '../../api/conversation'
import type { ConnectionState } from '../../api/useConversation'

const STATE_LABELS: Record<PipelineState, string> = {
  idle: 'Idle — say the wake word or press the button to talk',
  listening: 'Listening…',
  thinking: 'Thinking…',
  speaking: 'Speaking…',
}

const STATE_ICONS: Record<PipelineState, LucideIcon> = {
  idle: Mic,
  listening: Mic,
  thinking: Loader2,
  speaking: Volume2,
}

export interface ConversationStatusProps {
  connectionState: ConnectionState
  pipelineState: PipelineState
  errorMessage: string | null
}

// role="status" (implicit aria-live="polite") announces every state change
// to screen readers, not just sighted users — the state text itself is the
// accessible name, so there's nothing extra to wire up. Distinct from
// ClockWidget's deliberately *silent* self-updating pattern: these
// transitions are meaningful, infrequent events worth announcing, not
// per-second noise.
export function ConversationStatus({
  connectionState,
  pipelineState,
  errorMessage,
}: ConversationStatusProps) {
  if (connectionState !== 'open') {
    return (
      <div role="status">
        <Text variant="muted">
          {connectionState === 'connecting' && 'Connecting…'}
          {connectionState === 'closed' && 'Disconnected — reload the page to reconnect.'}
          {connectionState === 'error' && 'Connection error — reload the page to reconnect.'}
        </Text>
      </div>
    )
  }

  const Icon = STATE_ICONS[pipelineState]

  return (
    <div className="space-y-1">
      <div role="status" className="flex items-center gap-2">
        <Icon
          aria-hidden="true"
          className={clsx(
            'h-5 w-5 text-brand-600 dark:text-brand-400',
            pipelineState === 'thinking' && 'animate-spin',
          )}
        />
        <Text>{STATE_LABELS[pipelineState]}</Text>
      </div>
      {errorMessage && (
        <Text variant="muted" role="alert">
          {errorMessage}
        </Text>
      )}
    </div>
  )
}
