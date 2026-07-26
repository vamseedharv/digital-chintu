import { Card } from '../components/ui/Card'
import { Heading } from '../components/ui/Heading'
import { LinkButton } from '../components/ui/LinkButton'
import { Text } from '../components/ui/Text'
import { useTranslation } from '../i18n/useTranslation'

// A menu item and child of AppShell (see app/navigation.ts/app/router.tsx),
// also reachable on demand from the on-page Photo Frame panel — see
// PhotoFramePanel.tsx. No real photo storage/slideshow exists in this app
// (027_Photo_Frame, Phase 5, hasn't started); this is a clearly-labeled
// demo of the screen a real slideshow would occupy.
export function PhotoFramePage() {
  const { t } = useTranslation()

  return (
    <div className="mx-auto w-full max-w-2xl space-y-4">
      <LinkButton to="/" variant="ghost" size="sm">
        {t('common.backToHome')}
      </LinkButton>

      <div className="text-center">
        <Heading level={1}>{t('photoFrame.title')}</Heading>
      </div>

      <Card className="glass-tile relative flex h-72 items-center justify-center overflow-hidden text-center sm:h-96">
        <div
          aria-hidden="true"
          className="absolute inset-0 opacity-30 [background:repeating-linear-gradient(45deg,var(--color-slate-400)_0_10px,transparent_10px_24px)] dark:opacity-20 dark:[background:repeating-linear-gradient(45deg,var(--color-slate-600)_0_10px,transparent_10px_24px)]"
        />
        <p className="relative px-6 font-mono text-sm uppercase tracking-wider text-slate-500 dark:text-slate-400">
          {t('photoFrame.caption')}
        </p>
      </Card>

      <Text variant="muted" className="text-center">
        {t('photoFrame.voiceHints')}
      </Text>
      <Text
        variant="caption"
        className="text-center font-medium uppercase tracking-wide text-brand-600 dark:text-brand-400"
      >
        {t('photoFrame.demoNote')}
      </Text>
    </div>
  )
}
