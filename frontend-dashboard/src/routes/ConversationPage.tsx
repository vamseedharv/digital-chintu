import { useOutletContext } from 'react-router'
import type { AppShellContext } from '../app/AppShell'
import { Heading } from '../components/ui/Heading'
import { Text } from '../components/ui/Text'
import { ConversationStatus } from '../components/conversation/ConversationStatus'
import { ConversationTranscript } from '../components/conversation/ConversationTranscript'
import { VoiceControlButton } from '../components/conversation/VoiceControlButton'
import { useConversation } from '../api/useConversation'

export function ConversationPage() {
  const { appName } = useOutletContext<AppShellContext>()
  const { connectionState, pipelineState, transcript, errorMessage, triggerListening } =
    useConversation()

  const handleTrigger = () => {
    triggerListening().catch(() => {
      // A failed *request* itself (e.g. a network hiccup) is logged, not
      // surfaced as a blocking error — pipeline-level problems (STT/TTS
      // unavailable) already come through the WS "error" channel instead.
      console.error('Failed to trigger listening')
    })
  }

  return (
    <div className="space-y-6">
      <div>
        <Heading level={1}>Talk to {appName}</Heading>
        <Text variant="muted">
          Say the wake word, or press the button below, then speak. {appName} echoes back what it
          heard — real responses are a future feature.
        </Text>
      </div>

      <ConversationStatus
        connectionState={connectionState}
        pipelineState={pipelineState}
        errorMessage={errorMessage}
      />

      <VoiceControlButton
        pipelineState={pipelineState}
        disconnected={connectionState !== 'open'}
        onTrigger={handleTrigger}
      />

      <ConversationTranscript entries={transcript} />
    </div>
  )
}
