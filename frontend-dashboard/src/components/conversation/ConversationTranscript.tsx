import clsx from 'clsx'
import type { ConversationTurn } from '../../api/useConversation'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'

export interface ConversationTranscriptProps {
  turns: ConversationTurn[]
}

// aria-live="polite" on the list container announces each newly-added turn
// as it appears, without re-announcing the whole history — the standard
// technique for a live-updating log (see docs/architecture/09_UI_DESIGN_SYSTEM.md's
// accessibility notes for this app's general approach to live regions).
export function ConversationTranscript({ turns }: ConversationTranscriptProps) {
  const { t } = useTranslation()

  if (turns.length === 0) {
    return <Text variant="muted">{t('conversation.empty')}</Text>
  }

  return (
    <ol aria-live="polite" className="space-y-3">
      {turns.map((turn) => (
        <li
          key={turn.id}
          className={clsx(
            'rounded-2xl px-4 py-2 text-sm',
            turn.role === 'user'
              ? 'ml-auto max-w-[85%] bg-brand-100 text-brand-900 dark:border dark:border-brand-400/20 dark:bg-brand-500/20 dark:text-brand-50'
              : 'mr-auto max-w-[85%] bg-slate-100 text-slate-800 dark:border dark:border-slate-700/60 dark:bg-slate-800/60 dark:text-slate-100',
          )}
        >
          <span className="sr-only">
            {turn.role === 'user'
              ? t('conversation.youSaid')
              : t('conversation.assistantSaid')}{' '}
          </span>
          {turn.text}
        </li>
      ))}
    </ol>
  )
}
