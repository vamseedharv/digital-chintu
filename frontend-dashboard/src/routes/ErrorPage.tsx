import { isRouteErrorResponse, useRouteError } from 'react-router'
import { AlertTriangle } from 'lucide-react'
import { EmptyState } from '../components/ui/EmptyState'
import { LinkButton } from '../components/ui/LinkButton'
import { VoiceSurface } from '../components/voice/VoiceSurface'
import { useTranslation } from '../i18n/useTranslation'

export function ErrorPage() {
  const { t } = useTranslation()
  const error = useRouteError()

  // A route error response (404/500/etc.) carries its own status text,
  // which isn't meaningfully translatable (it's whatever the server/router
  // reports) — only the generic fallback below is.
  const description = isRouteErrorResponse(error)
    ? `${error.status} ${error.statusText}`
    : t('error.genericDescription')

  return (
    <VoiceSurface className="items-center justify-center">
      <div className="relative z-10">
        <EmptyState
          icon={AlertTriangle}
          title={t('error.title')}
          description={description}
          action={<LinkButton to="/">{t('common.backToHome')}</LinkButton>}
        />
      </div>
    </VoiceSurface>
  )
}
