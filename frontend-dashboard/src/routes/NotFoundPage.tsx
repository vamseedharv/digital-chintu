import { Compass } from 'lucide-react'
import { EmptyState } from '../components/ui/EmptyState'
import { LinkButton } from '../components/ui/LinkButton'
import { VoiceSurface } from '../components/voice/VoiceSurface'
import { useTranslation } from '../i18n/useTranslation'

export function NotFoundPage() {
  const { t } = useTranslation()

  return (
    <VoiceSurface className="items-center justify-center">
      <div className="relative z-10">
        <EmptyState
          icon={Compass}
          title={t('notFound.title')}
          description={t('notFound.description')}
          action={<LinkButton to="/">{t('common.backToHome')}</LinkButton>}
        />
      </div>
    </VoiceSurface>
  )
}
