import { Home } from 'lucide-react'
import { isToggleable, useHomeAssistant } from '../../api/useHomeAssistant'
import { useTranslation } from '../../i18n/useTranslation'
import { AriaButton } from '../voice/AriaButton'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

const PREVIEW_COUNT = 8

// 041_Home_Assistant's dashboard entry point — a read-only preview of
// the configured instance's entities, with a toggle for light/switch
// entities (see api/useHomeAssistant.ts's isToggleable), plus
// 042_Device_Control's "Turn off all lights" bulk control. Mirrors
// FilesWidget's own status+list split, except this widget is backed by
// a plugin's own router (/api/v1/plugins/home-assistant), not a core
// endpoint module.
export function HomeAssistantWidget() {
  const { t } = useTranslation()
  const {
    status,
    entitiesState,
    togglingEntityId,
    toggle,
    turningOffAllLights,
    turnOffAllLights,
  } = useHomeAssistant()

  const unavailable = status.kind === 'success' && !status.data.available
  const hasLightEntity =
    entitiesState.kind === 'success' &&
    (entitiesState.data ?? []).some((entity) => entity.domain === 'light')

  return (
    <WidgetCard icon={Home} title={t('dashboard.homeAssistant.title')}>
      {unavailable && (
        <Text variant="muted" role="alert">
          {t('dashboard.homeAssistant.unavailable')}
        </Text>
      )}

      {!unavailable && entitiesState.kind === 'loading' && (
        <span className="sr-only" role="status">
          {t('dashboard.homeAssistant.loadingSrOnly')}
        </span>
      )}

      {!unavailable && entitiesState.kind === 'error' && (
        <Text variant="muted">{t('dashboard.homeAssistant.loadError')}</Text>
      )}

      {!unavailable && entitiesState.kind === 'unavailable' && (
        <Text variant="muted" role="alert">
          {t('dashboard.homeAssistant.unavailable')}
        </Text>
      )}

      {!unavailable && entitiesState.kind === 'success' && entitiesState.data.length === 0 && (
        <Text variant="muted">{t('dashboard.homeAssistant.empty')}</Text>
      )}

      {!unavailable && entitiesState.kind === 'success' && entitiesState.data.length > 0 && (
        <ul className="space-y-1.5">
          {entitiesState.data.slice(0, PREVIEW_COUNT).map((entity) => {
            const name = entity.friendly_name ?? entity.entity_id
            return (
              <li key={entity.entity_id} className="flex items-center justify-between gap-2">
                <Text className="truncate">{name}</Text>
                {isToggleable(entity) ? (
                  <AriaButton
                    type="button"
                    variant="ghost"
                    onClick={() => void toggle(entity)}
                    loading={togglingEntityId === entity.entity_id}
                    aria-label={t('dashboard.homeAssistant.toggle', { name })}
                  >
                    {entity.state}
                  </AriaButton>
                ) : (
                  <Text variant="caption">{entity.state}</Text>
                )}
              </li>
            )
          })}
        </ul>
      )}

      {!unavailable && hasLightEntity && (
        <AriaButton
          type="button"
          variant="ghost"
          className="mt-3"
          onClick={() => void turnOffAllLights()}
          loading={turningOffAllLights}
        >
          {t('dashboard.homeAssistant.turnOffAllLights')}
        </AriaButton>
      )}
    </WidgetCard>
  )
}
