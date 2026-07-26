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
            'rounded-2xl border px-4 py-3 text-sm backdrop-blur-sm',
            turn.role === 'user'
              ? 'ml-auto max-w-[85%] border-brand-400/30 bg-brand-100/70 text-brand-900 dark:border-brand-400/30 dark:bg-brand-500/15 dark:text-brand-50'
              : 'glass mr-auto max-w-[85%] text-slate-800 dark:text-slate-100',
          )}
        >
          <span className="mb-1 block font-mono text-[10px] uppercase tracking-wider text-slate-500 opacity-70 dark:text-slate-400">
            {turn.role === 'user' ? t('conversation.youSaid') : t('conversation.assistantSaid')}
          </span>
          {turn.text}
        </li>
      ))}
    </ol>
  )
}
