import { useConversation } from '../api/useConversation'
import { ConversationTranscript } from '../components/conversation/ConversationTranscript'
import { PushToTalkButton } from '../components/conversation/PushToTalkButton'
import { VoiceStateIndicator } from '../components/conversation/VoiceStateIndicator'
import { Card } from '../components/ui/Card'
import { Heading } from '../components/ui/Heading'
import { Text } from '../components/ui/Text'

export function ConversationPage() {
  const {
    connectionState,
    voiceState,
    statusSnapshot,
    turns,
    liveMessage,
    speakUnavailable,
    startListening,
  } = useConversation()

  const sttUnavailable = statusSnapshot !== null && !statusSnapshot.stt.available
  const ttsUnavailable = statusSnapshot !== null && !statusSnapshot.tts.available

  return (
    <div className="space-y-6">
      <Heading level={1}>Conversation</Heading>

      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <VoiceStateIndicator
            voiceState={voiceState}
            connectionState={connectionState}
            liveMessage={liveMessage}
          />
          <PushToTalkButton
            voiceState={voiceState}
            connectionState={connectionState}
            onPress={() => void startListening()}
          />
        </div>

        {sttUnavailable && (
          <Text variant="muted" role="note">
            Speech-to-text isn't available on this server
            {statusSnapshot?.stt.reason ? ` (${statusSnapshot.stt.reason})` : ''} — transcripts
            won't appear, but wake events will still show below.
          </Text>
        )}
        {(ttsUnavailable || speakUnavailable) && (
          <Text variant="muted" role="note">
            Spoken responses aren't available right now — transcripts will still appear as text.
          </Text>
        )}

        <ConversationTranscript turns={turns} />
      </Card>
    </div>
  )
}
