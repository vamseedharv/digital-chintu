import { Mic } from 'lucide-react'
import { Button } from '../ui/Button'
import { useTranslation } from '../../i18n/useTranslation'
import type { ConnectionState, VoiceState } from '../../api/useConversation'

export interface PushToTalkButtonProps {
  voiceState: VoiceState
  connectionState: ConnectionState
  onPress: () => void
}

// Triggers the server's own push-to-talk fallback (POST /api/v1/wake-word/trigger)
// — this never records or requests microphone access in the browser itself.
// The assistant's microphone is the server/device's own audio input (see
// docs/features/011_Wake_Word.md); this dashboard is a remote control/
// monitor for it, on any platform, with no OS-specific permission dialogs.
export function PushToTalkButton({ voiceState, connectionState, onPress }: PushToTalkButtonProps) {
  const { t } = useTranslation()
  const busy = voiceState !== 'idle'
  const disabled = busy || connectionState !== 'open'

  return (
    <Button
      type="button"
      onClick={onPress}
      disabled={disabled}
      aria-label={t('conversation.startListening')}
    >
      <Mic aria-hidden="true" className="h-4 w-4" />
      {busy ? t('conversation.listeningInProgress') : t('conversation.pushToTalk')}
    </Button>
  )
}
