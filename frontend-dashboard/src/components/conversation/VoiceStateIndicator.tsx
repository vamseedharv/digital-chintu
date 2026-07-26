import clsx from 'clsx'
import { Loader2, Mic, Volume2, WifiOff } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { ConnectionState, VoiceState } from '../../api/useConversation'
import { useTranslation } from '../../i18n/useTranslation'

type OrbState = VoiceState | 'disconnected'

const ORB_ICON: Record<OrbState, LucideIcon> = {
  idle: Mic,
  listening: Mic,
  thinking: Loader2,
  speaking: Volume2,
  disconnected: WifiOff,
}

// The orb's background + glow per state — a purely decorative (aria-hidden)
// visual, see this component's own docstring below for why the actual
// accessible content is unchanged.
const ORB_CLASSES: Record<OrbState, string> = {
  idle: 'bg-slate-300 dark:bg-slate-700',
  listening:
    'bg-gradient-to-br from-cyan-400 to-brand-500 shadow-[0_0_40px_-6px_var(--color-cyan-400)]',
  thinking:
    'bg-gradient-to-br from-brand-400 to-brand-600 shadow-[0_0_32px_-8px_var(--color-brand-500)]',
  speaking:
    'bg-gradient-to-br from-emerald-400 to-emerald-600 shadow-[0_0_32px_-8px_var(--color-emerald-400)]',
  disconnected: 'bg-slate-300 dark:bg-slate-700',
}

const ORB_ICON_CLASSES: Record<OrbState, string> = {
  idle: 'text-slate-600 dark:text-slate-300',
  listening: 'text-white',
  thinking: 'text-white',
  speaking: 'text-white',
  disconnected: 'text-slate-600 dark:text-slate-300',
}

// A short equalizer animation while listening — purely decorative (no real
// audio-amplitude data flows from the backend, see docs/features/
// 011_Wake_Word.md: the mic is server-side, not the browser's), matching
// the reference design's waveform without implying data this app doesn't
// have.
const EQUALIZER_BAR_HEIGHTS_PX = [6, 14, 20, 12, 8]

export interface VoiceStateIndicatorProps {
  voiceState: VoiceState
  connectionState: ConnectionState
  liveMessage: string
}

// The single visible element carrying the accessible name is still the
// `role="status" aria-live="polite"` paragraph at the bottom — unchanged
// from before this component grew a decorative orb/equalizer, so screen
// reader behavior (and every existing test) is identical to before: the
// orb and equalizer are `aria-hidden="true"` siblings, not a replacement
// for the text. `liveMessage` (from useConversation) already carries the
// right detail per state — "Listening for your request.", "Heard: X.
// Thinking.", etc. — shown verbatim, same reasoning as always.
export function VoiceStateIndicator({
  voiceState,
  connectionState,
  liveMessage,
}: VoiceStateIndicatorProps) {
  const { t } = useTranslation()
  const disconnected = connectionState !== 'open'
  const orbState: OrbState = disconnected ? 'disconnected' : voiceState
  const Icon = ORB_ICON[orbState]

  return (
    <div className="flex flex-col items-center gap-3">
      <div aria-hidden="true" className="relative flex h-20 w-20 items-center justify-center">
        {(orbState === 'listening' || orbState === 'speaking') && (
          <>
            <span className="absolute inset-0 rounded-full border border-brand-400/50 motion-safe:animate-[ring-pulse_calc(2.2s*var(--motion-scale,1))_ease-out_infinite] dark:border-brand-300/60" />
            <span
              className="absolute inset-0 rounded-full border border-cyan-400/40 motion-safe:animate-[ring-pulse_calc(2.2s*var(--motion-scale,1))_ease-out_infinite] dark:border-cyan-300/50"
              style={{ animationDelay: '0.7s' }}
            />
          </>
        )}
        <span
          className={clsx(
            'absolute inset-0 rounded-full transition-colors duration-300',
            ORB_CLASSES[orbState],
          )}
        />
        <Icon
          className={clsx(
            'relative h-7 w-7',
            ORB_ICON_CLASSES[orbState],
            orbState === 'thinking' && 'animate-spin',
          )}
        />
      </div>

      {orbState === 'listening' && (
        <div aria-hidden="true" className="flex h-6 items-end gap-1">
          {EQUALIZER_BAR_HEIGHTS_PX.map((heightPx, index) => (
            <span
              key={index}
              className="w-1 animate-pulse rounded-full bg-cyan-400"
              style={{ height: `${heightPx}px`, animationDelay: `${index * 100}ms` }}
            />
          ))}
        </div>
      )}

      <p
        role="status"
        aria-live="polite"
        className="text-sm font-medium text-slate-700 dark:text-slate-200"
      >
        {connectionState === 'connecting' ? t('conversation.status.connecting') : liveMessage}
      </p>
    </div>
  )
}
