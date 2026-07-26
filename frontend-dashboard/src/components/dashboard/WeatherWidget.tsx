import {
  Cloud,
  CloudDrizzle,
  CloudFog,
  CloudLightning,
  CloudRain,
  CloudSnow,
  CloudSun,
  Sun,
  type LucideIcon,
} from 'lucide-react'
import type { ForecastPeriodResponse } from '../../api/weather'
import { useWeather } from '../../api/useWeather'
import { INTL_TAG } from '../../i18n/translations'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

// OpenWeatherMap's "main" condition names -> a Lucide icon, so this
// widget shows a visual glyph without depending on OpenWeatherMap's own
// icon CDN (an extra external image fetch this app's offline-first
// posture would rather avoid — see docs/features/023_Weather.md).
// Unmapped conditions fall back to a plain cloud, never a broken image.
const CONDITION_ICON: Record<string, LucideIcon> = {
  Clear: Sun,
  Clouds: Cloud,
  Rain: CloudRain,
  Drizzle: CloudDrizzle,
  Thunderstorm: CloudLightning,
  Snow: CloudSnow,
  Mist: CloudFog,
  Fog: CloudFog,
  Haze: CloudFog,
}

function conditionIcon(condition: string): LucideIcon {
  return CONDITION_ICON[condition] ?? Cloud
}

interface ForecastItemProps {
  period: ForecastPeriodResponse
  intlTag: string
}

function ForecastItem({ period, intlTag }: ForecastItemProps) {
  const Icon = conditionIcon(period.condition)
  return (
    <li className="flex flex-col items-center gap-1">
      <Text variant="caption">
        {new Date(period.at).toLocaleTimeString(intlTag, { hour: 'numeric' })}
      </Text>
      <Icon className="h-5 w-5 text-brand-600 dark:text-brand-400" aria-hidden="true" />
      <Text variant="caption">{Math.round(period.temperature_c)}°</Text>
    </li>
  )
}

// 023_Weather's dashboard entry point — current conditions plus a short
// forecast for the location configured in Settings. Read-only, same
// "fetch on mount" shape as CalendarWidget/RemindersWidget; the provider
// API key itself is never touched here — it's a write-only Secret set
// from the Settings page (see docs/architecture/06_SECURITY.md).
export function WeatherWidget() {
  const { t, locale } = useTranslation()
  const { weatherState } = useWeather()
  const intlTag = INTL_TAG[locale]

  return (
    <WidgetCard icon={CloudSun} title={t('dashboard.weather.title')}>
      {weatherState.kind === 'unavailable' && (
        <Text variant="muted">{t('dashboard.weather.unavailable')}</Text>
      )}

      {weatherState.kind === 'error' && (
        <Text variant="muted">{t('dashboard.weather.loadError')}</Text>
      )}

      {weatherState.kind === 'success' && (
        <div>
          <div className="flex items-center gap-3">
            {(() => {
              const Icon = conditionIcon(weatherState.data.current.condition)
              return (
                <Icon
                  className="h-9 w-9 shrink-0 text-brand-600 dark:text-brand-400"
                  aria-hidden="true"
                />
              )
            })()}
            <div className="min-w-0">
              <Text className="text-2xl font-semibold text-slate-900 dark:text-slate-50">
                {Math.round(weatherState.data.current.temperature_c)}°C
              </Text>
              <Text variant="caption" className="capitalize">
                {weatherState.data.current.description}
              </Text>
            </div>
          </div>

          <Text variant="caption" className="mt-2">
            {t('dashboard.weather.details', {
              feelsLike: Math.round(weatherState.data.current.feels_like_c),
              humidity: weatherState.data.current.humidity_pct,
              wind: weatherState.data.current.wind_speed_ms,
            })}
          </Text>

          {weatherState.data.forecast.length > 0 && (
            <ul className="mt-3 flex justify-between gap-2">
              {weatherState.data.forecast.slice(0, 4).map((period) => (
                <ForecastItem key={period.at} period={period} intlTag={intlTag} />
              ))}
            </ul>
          )}
        </div>
      )}
    </WidgetCard>
  )
}
