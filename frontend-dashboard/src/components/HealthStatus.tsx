import type { HealthState } from '../api/useHealth'
import { useTranslation } from '../i18n/useTranslation'
import { Card } from './ui/Card'
import { Heading } from './ui/Heading'
import { Skeleton } from './ui/Skeleton'

export function HealthStatus({ health }: { health: HealthState }) {
  const { t } = useTranslation()

  return (
    <Card>
      <Heading level={2}>{t('health.title')}</Heading>

      {health.kind === 'loading' && (
        <div className="mt-3" role="status">
          <span className="sr-only">{t('health.checkingSrOnly')}</span>
          <Skeleton className="h-4 w-48" />
        </div>
      )}

      {health.kind === 'success' && (
        <p className="mt-2 text-emerald-600 dark:text-emerald-400" role="status">
          {t('health.ok', {
            appName: health.data.app_name,
            status: health.data.status,
            environment: health.data.environment,
          })}
        </p>
      )}

      {health.kind === 'error' && (
        <p className="mt-2 text-red-600 dark:text-red-400" role="alert">
          {t('health.error')}
        </p>
      )}
    </Card>
  )
}
