import { AnimatePresence, motion } from 'framer-motion'
import { useConversation } from '../api/useConversation'
import { useSettings } from '../api/useSettings'
import { NotificationBell } from '../components/notifications/NotificationBell'
import { ProfileSwitcher } from '../components/profile/ProfileSwitcher'
import { BarVisualizer } from '../components/voice/BarVisualizer'
import { FallbackNav } from '../components/voice/FallbackNav'
import { OrbVisualizer } from '../components/voice/OrbVisualizer'
import { VoiceSurface } from '../components/voice/VoiceSurface'
import { ConversationTranscript } from '../components/conversation/ConversationTranscript'
import { PushToTalkButton } from '../components/conversation/PushToTalkButton'
import { VoiceStateIndicator } from '../components/conversation/VoiceStateIndicator'
import { Text } from '../components/ui/Text'
import { useTranslation } from '../i18n/useTranslation'
import { useBrowserWakeWord } from '../voice/useBrowserWakeWord'

// Hosts two of the source design's screens — "LISTENING / THINKING" and
// "CONVERSATION" — as real sub-states of the SAME live `voiceState`
// (api/useConversation.ts), switching automatically rather than via the
// design's demo screen-switcher. Ported tag-by-tag: no page-title chrome
// (the design has none — only an sr-only heading for screen readers), the
// Listening screen's exact centered/gap-36 layout, and the Conversation
// screen's exact padded/max-w-[1000px] column.
export function ConversationPage() {
  const { t } = useTranslation()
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
  const showListeningVisual = voiceState === 'listening' || voiceState === 'thinking'

  // 051_Browser_Wake_Word: runs alongside useConversation, not instead of
  // it — a local detection here reports through the same WS pipeline
  // useConversation already listens to (see useBrowserWakeWord's own
  // docstring), so no additional wiring is needed beyond mounting it.
  const settingsState = useSettings().state
  const browserWakeWordSettings =
    settingsState.kind === 'success'
      ? {
          enabled: settingsState.data.browser_wake_word_enabled,
          modelName: settingsState.data.wake_word_model,
          sensitivity: settingsState.data.wake_word_sensitivity,
        }
      : { enabled: false, modelName: '', sensitivity: 0.5 }
  const browserWakeWord = useBrowserWakeWord(browserWakeWordSettings)

  return (
    <VoiceSurface>
      <h1 className="sr-only">{t('conversation.title')}</h1>
      <div className="absolute right-5 top-5 z-20 flex items-center gap-2">
        <ProfileSwitcher />
        <NotificationBell />
        <FallbackNav />
      </div>

      <AnimatePresence mode="wait">
        {showListeningVisual ? (
          <motion.div
            key="listening"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="relative z-10 flex flex-1 flex-col items-center justify-center gap-9"
          >
            <OrbVisualizer size="lg" />
            <BarVisualizer />
            <div className="text-2xl font-semibold tracking-[-0.01em]">
              {t('conversation.listeningHeading')}
            </div>
            <p
              role="status"
              aria-live="polite"
              className="font-[family-name:var(--font-mono-aria)] text-[15px]"
              style={{ color: 'var(--aria-muted0)' }}
            >
              {liveMessage}
            </p>
          </motion.div>
        ) : (
          <motion.div
            key="transcript"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="relative z-10 mx-auto flex w-full min-w-0 max-w-[1000px] flex-1 flex-col overflow-y-auto px-[60px] py-12"
          >
            <div
              className="mb-6 font-[family-name:var(--font-mono-aria)] text-[13px] uppercase tracking-[0.06em]"
              style={{ color: 'oklch(0.6 0.04 260)' }}
            >
              {t('conversation.title')} — {t('conversation.liveTranscript')}
            </div>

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
              <Text variant="muted" role="note" className="mt-3">
                {t('conversation.sttUnavailable', {
                  reasonSuffix: statusSnapshot?.stt.reason ? ` (${statusSnapshot.stt.reason})` : '',
                })}
              </Text>
            )}
            {(ttsUnavailable || speakUnavailable) && (
              <Text variant="muted" role="note" className="mt-3">
                {t('conversation.ttsUnavailable')}
              </Text>
            )}
            {browserWakeWord.state === 'error' && (
              <Text variant="muted" role="note" className="mt-3">
                {t('conversation.browserWakeWordUnavailable', {
                  reasonSuffix: browserWakeWord.error ? ` (${browserWakeWord.error})` : '',
                })}
              </Text>
            )}

            <div className="mt-6">
              <ConversationTranscript turns={turns} />
            </div>

            <div className="mt-auto flex items-center gap-3.5 pt-5">
              <OrbVisualizer size="sm" />
              <span className="text-sm" style={{ color: 'var(--aria-muted0)' }}>
                {t('conversation.sayToContinue')}
              </span>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </VoiceSurface>
  )
}
