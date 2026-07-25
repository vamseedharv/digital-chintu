import { Card } from '../components/ui/Card'
import { Heading } from '../components/ui/Heading'
import { LinkButton } from '../components/ui/LinkButton'
import { Text } from '../components/ui/Text'
import { useTranslation } from '../i18n/useTranslation'

// A sibling of AppShell (see app/router.tsx), not one of its children: the
// reference design shows this as a fullscreen screen with no sidebar/nav
// chrome, "launched on demand from the Now Playing tile" — see
// NowPlayingWidget.tsx. No real YouTube/Spotify playback exists in this
// app (Phase 5's 025_Spotify/026_YouTube haven't started); this is a
// clearly-labeled demo of the screen a real player would occupy.
export function MediaPage() {
  const { t } = useTranslation()

  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-6 p-6">
      <div className="w-full max-w-2xl space-y-4">
        <LinkButton to="/" variant="ghost" size="sm">
          {t('common.backToHome')}
        </LinkButton>

        <div className="text-center">
          <Heading level={1}>{t('media.title')}</Heading>
          <Text variant="muted" className="mt-1">
            {t('media.openedFrom')}
          </Text>
        </div>

        <Card className="relative flex h-72 items-center justify-center overflow-hidden text-center sm:h-96">
          <div
            aria-hidden="true"
            className="absolute inset-0 opacity-30 [background:repeating-linear-gradient(45deg,var(--color-slate-400)_0_10px,transparent_10px_24px)] dark:opacity-20 dark:[background:repeating-linear-gradient(45deg,var(--color-slate-600)_0_10px,transparent_10px_24px)]"
          />
          <p className="relative px-6 font-mono text-sm uppercase tracking-wider text-slate-500 dark:text-slate-400">
            {t('media.caption')}
          </p>
        </Card>

        <Text variant="muted" className="text-center">
          {t('media.voiceHints')}
        </Text>
        <Text
          variant="caption"
          className="text-center font-medium uppercase tracking-wide text-brand-600 dark:text-brand-400"
        >
          {t('media.demoNote')}
        </Text>
      </div>
    </div>
  )
}
