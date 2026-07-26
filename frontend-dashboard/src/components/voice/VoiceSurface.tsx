import clsx from 'clsx'
import type { HTMLAttributes } from 'react'

export type VoiceSurfaceProps = HTMLAttributes<HTMLDivElement>

// The Aria kiosk surface's root container — matches the source design's own
// root div exactly: full viewport (`width:100%; height:100vh; overflow:
// hidden`), the dual radial-glow background, and the faint grid overlay,
// all driven by the --aria-* custom properties AppearanceProvider
// maintains on <html> (see theme/AppearanceProvider.tsx). This renders as a
// TV app / phone / tablet / laptop secondary-display surface, not a
// conventional website — every top-level screen (Home, Listening/
// Conversation, Media, Photo Frame, Onboarding, Settings) renders through
// this and nothing else wraps it (no sidebar, no header bar — see
// app/AppShell.tsx). `h-dvh`/`w-dvw` (dynamic viewport units, not `vh`/`vw`)
// so mobile browser chrome and TV/tablet safe-areas are accounted for.
export function VoiceSurface({ className, children, ...props }: VoiceSurfaceProps) {
  return (
    <div
      className={clsx(
        'relative isolate flex h-dvh w-dvw flex-col overflow-hidden font-[family-name:var(--font-display)] text-[color:var(--aria-text0)]',
        className,
      )}
      style={{
        background: [
          'radial-gradient(ellipse 900px 600px at 15% -5%, oklch(0.28 0.09 var(--aria-h1) / 0.5), transparent 60%)',
          'radial-gradient(ellipse 900px 700px at 100% 10%, oklch(0.26 0.09 var(--aria-h2) / 0.4), transparent 60%)',
          'var(--aria-bg0)',
        ].join(', '),
      }}
      {...props}
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{
          backgroundImage:
            'linear-gradient(var(--aria-grid0) 1px, transparent 1px), linear-gradient(90deg, var(--aria-grid0) 1px, transparent 1px)',
          backgroundSize: '44px 44px',
        }}
      />
      {children}
    </div>
  )
}
