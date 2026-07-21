import { MessageSquare } from 'lucide-react'
import { Card } from '../ui/Card'
import { Heading } from '../ui/Heading'
import { Text } from '../ui/Text'
import { EmptyState } from '../ui/EmptyState'
import type { TranscriptEntry } from '../../api/useConversation'

export interface ConversationTranscriptProps {
  entries: TranscriptEntry[]
}

const TRIGGER_LABELS: Record<TranscriptEntry['trigger'], string> = {
  audio: 'Wake word',
  manual: 'Push-to-talk',
  browser: 'Browser mic',
}

// Session-only — no server-side history exists yet (see
// docs/features/014_Conversation_UI.md); reloading the page clears it.
export function ConversationTranscript({ entries }: ConversationTranscriptProps) {
  return (
    <Card>
      <Heading level={2}>Transcript</Heading>
      <div className="mt-3">
        {entries.length === 0 ? (
          <EmptyState
            icon={MessageSquare}
            title="Nothing yet"
            description="Say the wake word or press the talk button to start."
          />
        ) : (
          <ul className="space-y-2">
            {entries.map((entry) => (
              <li key={entry.id} className="rounded-lg bg-slate-100 px-3 py-2 dark:bg-slate-800">
                <Text>{entry.text}</Text>
                <Text variant="caption">{TRIGGER_LABELS[entry.trigger]}</Text>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  )
}
