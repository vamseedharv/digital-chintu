import { Wifi } from 'lucide-react'
import type { HealthState } from '../api/useHealth'
import { useTranslation } from '../i18n/useTranslation'
import type { IconBadgeAccent } from './ui/IconBadge'
import { Skeleton } from './ui/Skeleton'
import { WidgetCard } from './dashboard/WidgetCard'

export function HealthStatus({
  health,
  accent,
}: {
  health: HealthState
  accent?: IconBadgeAccent
}) {
  const { t } = useTranslation()

  return (
    <WidgetCard icon={Wifi} title={t('health.title')} accent={accent}>
      {health.kind === 'loading' && (
        <div className="mt-1" role="status">
          <span className="sr-only">{t('health.checkingSrOnly')}</span>
          <Skeleton className="h-4 w-48" />
        </div>
      )}

      {health.kind === 'success' && (
        <p className="mt-1 text-emerald-600 dark:text-emerald-400" role="status">
          {t('health.ok', {
            appName: health.data.app_name,
            status: health.data.status,
            environment: health.data.environment,
          })}
        </p>
      )}

      {health.kind === 'error' && (
        <p className="mt-1 text-red-600 dark:text-red-400" role="alert">
          {t('health.error')}
        </p>
      )}
    </WidgetCard>
  )
}
