// The breathing-orb visualization from the Listening screen (full "lg" —
// pulsing rings + a dashed rotating ring + a breathing core) and the small
// avatar next to the Conversation transcript's "say the wake word to
// continue" footer ("sm" — just the breathing core). All durations read
// --aria-motion (Calm/Dynamic, see theme/appearance.ts) via CSS calc() so
// motion energy affects this exactly like the source design's `var(--aM)`.
export interface OrbVisualizerProps {
  size?: 'lg' | 'sm'
}

export function OrbVisualizer({ size = 'lg' }: OrbVisualizerProps) {
  if (size === 'sm') {
    return (
      <div
        aria-hidden="true"
        className="h-11 w-11 shrink-0 rounded-full"
        style={{
          background:
            'radial-gradient(circle at 35% 30%, oklch(0.7 0.18 var(--aria-h1)), oklch(0.4 0.14 var(--aria-h2)))',
          boxShadow: '0 0 24px oklch(0.6 0.18 var(--aria-h1) / var(--aria-glow-a))',
          animation: 'aria-breathe calc(3s * var(--aria-motion)) ease-in-out infinite',
        }}
      />
    )
  }

  return (
    <div
      aria-hidden="true"
      className="relative flex h-[260px] w-[260px] items-center justify-center"
    >
      <div
        className="absolute h-full w-full rounded-full"
        style={{
          border: '1px solid oklch(0.65 0.16 var(--aria-h1) / var(--aria-glow-a))',
          animation: 'aria-ringpulse calc(2.2s * var(--aria-motion)) ease-out infinite',
        }}
      />
      <div
        className="absolute h-full w-full rounded-full"
        style={{
          border: '1px solid oklch(0.65 0.18 var(--aria-h2) / var(--aria-border-a))',
          animation: 'aria-ringpulse calc(2.2s * var(--aria-motion)) ease-out infinite 0.7s',
        }}
      />
      <div
        className="absolute h-full w-full rounded-full"
        style={{
          border: '1px solid oklch(0.65 0.16 var(--aria-h1) / 0.3)',
          animation: 'aria-ringpulse calc(2.2s * var(--aria-motion)) ease-out infinite 1.4s',
        }}
      />
      <div
        className="absolute h-[190px] w-[190px] rounded-full"
        style={{
          border: '2px dashed oklch(0.55 0.1 var(--aria-h1) / 0.4)',
          animation: 'aria-spin calc(12s * var(--aria-motion)) linear infinite',
        }}
      />
      <div
        className="h-[150px] w-[150px] rounded-full"
        style={{
          background:
            'radial-gradient(circle at 35% 30%, oklch(0.72 0.18 var(--aria-h1)), oklch(0.4 0.14 var(--aria-h2)))',
          boxShadow:
            '0 0 70px oklch(0.6 0.2 var(--aria-h1) / var(--aria-glow-a)), inset 0 0 30px oklch(1 0 0 / 0.2)',
          animation: 'aria-breathe calc(2.6s * var(--aria-motion)) ease-in-out infinite',
        }}
      />
    </div>
  )
}
