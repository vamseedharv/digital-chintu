import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { useSettings } from '../api/useSettings'
import type { DashboardLayoutItem, SttModel, ThemePreference, WakeWordModel } from '../api/settings'
import { deleteHomeAssistantToken, setHomeAssistantToken } from '../api/homeAssistant'
import { fetchCurrentUserSettings, updateCurrentUserSettings } from '../api/users'
import {
  deleteSpotifyCredentials,
  disconnectSpotify,
  fetchSpotifyAuthorizeUrl,
  setSpotifyCredentials,
} from '../api/spotify'
import { useSpotifyStatus } from '../api/useSpotify'
import { deleteWeatherApiKey, setWeatherApiKey } from '../api/weather'
import { deleteYouTubeApiKey, setYouTubeApiKey } from '../api/youtube'
import { DashboardLayoutSection } from '../components/dashboard/DashboardLayoutSection'
import { NotificationBell } from '../components/notifications/NotificationBell'
import { ProfileSwitcher } from '../components/profile/ProfileSwitcher'
import { DEFAULT_DASHBOARD_LAYOUT } from '../dashboard/widgetLayout'
import { AriaButton } from '../components/voice/AriaButton'
import { FallbackNav } from '../components/voice/FallbackNav'
import { VoiceSurface } from '../components/voice/VoiceSurface'
import { Heading } from '../components/ui/Heading'
import { LinkButton } from '../components/ui/LinkButton'
import { Skeleton } from '../components/ui/Skeleton'
import { Text } from '../components/ui/Text'
import { useTranslation } from '../i18n/useTranslation'
import { RECOMMENDED_TTS_VOICES } from '../i18n/translations'
import { useUserAuthContext } from '../users/useUserAuthContext'
import {
  COLOR_THEMES,
  GLOW_INTENSITIES,
  MOTION_ENERGIES,
  type ColorTheme,
  type GlowIntensity,
  type MotionEnergy,
} from '../theme/appearance'
import {
  COLOR_THEME_LABEL_KEY,
  GLOW_INTENSITY_LABEL_KEY,
  MOTION_ENERGY_LABEL_KEY,
} from '../theme/appearanceLabels'
import { useAppearance } from '../theme/useAppearance'
import { useTheme } from '../theme/useTheme'

// A single settings row — label + description on the left, the control as
// a right-aligned pill on the right, divided by a bottom border. Ported
// tag-by-tag from the source design's own "SETTINGS" screen row shape
// (`justify-content:space-between`, the value rendered as a rounded-full
// chip) — the design's own rows are static demo text, these are real
// controls styled to match that same chip.
function SettingsRow({
  label,
  description,
  children,
}: {
  label: string
  description?: string
  children: ReactNode
}) {
  return (
    <div
      className="flex items-center justify-between gap-4 py-5"
      style={{ borderBottom: '1px solid oklch(0.4 0.06 var(--aria-h1) / 0.25)' }}
    >
      <div className="min-w-0">
        <div className="text-base font-semibold" style={{ color: 'var(--aria-text0)' }}>
          {label}
        </div>
        {description && (
          <div className="mt-0.5 text-[13px]" style={{ color: 'var(--aria-muted0)' }}>
            {description}
          </div>
        )}
      </div>
      <div className="flex-shrink-0">{children}</div>
    </div>
  )
}

const CHIP_CLASSES =
  'rounded-full px-[18px] py-2 text-[13px] font-semibold shadow-none focus-visible:outline-none max-w-[13rem]'
const CHIP_STYLE = {
  background: 'oklch(0.24 0.06 var(--aria-h1) / var(--aria-border-a))',
  border: '1px solid oklch(0.55 0.14 var(--aria-h1) / var(--aria-glow-a))',
  color: 'oklch(0.88 0.04 var(--aria-h1))',
}

function ChipSelect<Value extends string>({
  value,
  onChange,
  options,
  ariaLabel,
}: {
  value: Value
  onChange: (value: Value) => void
  options: { value: Value; label: string }[]
  ariaLabel: string
}) {
  return (
    <select
      aria-label={ariaLabel}
      value={value}
      onChange={(event) => onChange(event.target.value as Value)}
      className={CHIP_CLASSES}
      style={CHIP_STYLE}
    >
      {options.map((option) => (
        <option key={option.value} value={option.value} style={{ color: 'black' }}>
          {option.label}
        </option>
      ))}
    </select>
  )
}

function ChipTextInput({
  value,
  onChange,
  ariaLabel,
  maxLength,
  placeholder,
  type = 'text',
  required = true,
}: {
  value: string
  onChange: (value: string) => void
  ariaLabel: string
  maxLength: number
  placeholder?: string
  type?: 'text' | 'url'
  required?: boolean
}) {
  return (
    <input
      type={type}
      aria-label={ariaLabel}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      maxLength={maxLength}
      placeholder={placeholder}
      required={required}
      className={CHIP_CLASSES}
      style={CHIP_STYLE}
    />
  )
}

type ApiKeyFieldState =
  | { kind: 'idle' }
  | { kind: 'saving' }
  | { kind: 'saved'; action: 'set' | 'clear' }
  | { kind: 'error' }

// The OpenWeatherMap API key is a Secret (SecretsService), not a Setting
// — it never round-trips through useSettings' draft-state/handleSubmit
// flow the way weather_location does, since GET /api/v1/settings never
// echoes it back (see docs/architecture/06_SECURITY.md). This field is
// its own tiny write-only form: type a value, Save calls
// PUT /api/v1/weather/api-key directly and clears the input afterward
// (there is nothing to redisplay), Clear calls DELETE.
function WeatherApiKeyField() {
  const { t } = useTranslation()
  const [value, setValue] = useState('')
  const [state, setState] = useState<ApiKeyFieldState>({ kind: 'idle' })

  async function handleSave() {
    setState({ kind: 'saving' })
    try {
      await setWeatherApiKey(value)
      setValue('')
      setState({ kind: 'saved', action: 'set' })
    } catch {
      setState({ kind: 'error' })
    }
  }

  async function handleClear() {
    setState({ kind: 'saving' })
    try {
      await deleteWeatherApiKey()
      setValue('')
      setState({ kind: 'saved', action: 'clear' })
    } catch {
      setState({ kind: 'error' })
    }
  }

  return (
    <SettingsRow
      label={t('settings.weatherApiKey.label')}
      description={t('settings.weatherApiKey.description')}
    >
      <div className="flex items-center gap-2">
        <ChipTextInput
          ariaLabel={t('settings.weatherApiKey.label')}
          value={value}
          onChange={setValue}
          placeholder={t('settings.weatherApiKey.placeholder')}
          maxLength={200}
          required={false}
        />
        <AriaButton
          type="button"
          variant="ghost"
          onClick={() => void handleSave()}
          loading={state.kind === 'saving'}
          disabled={!value.trim()}
        >
          {t('settings.weatherApiKey.save')}
        </AriaButton>
        <AriaButton type="button" variant="ghost" onClick={() => void handleClear()}>
          {t('settings.weatherApiKey.clear')}
        </AriaButton>
      </div>
      {state.kind === 'saved' && (
        <Text role="status" variant="caption" className="mt-1">
          {state.action === 'set'
            ? t('settings.weatherApiKey.saved')
            : t('settings.weatherApiKey.cleared')}
        </Text>
      )}
      {state.kind === 'error' && (
        <Text role="alert" variant="caption" className="mt-1 text-red-400">
          {t('settings.weatherApiKey.error')}
        </Text>
      )}
    </SettingsRow>
  )
}

// The Home Assistant long-lived access token is a Secret, same
// write-only shape as WeatherApiKeyField above — it pairs with
// homeassistant_base_url (a plain Setting, handled by handleSubmit like
// weather_location) the same way weather_api_key pairs with
// weather_location.
function HomeAssistantTokenField() {
  const { t } = useTranslation()
  const [value, setValue] = useState('')
  const [state, setState] = useState<ApiKeyFieldState>({ kind: 'idle' })

  async function handleSave() {
    setState({ kind: 'saving' })
    try {
      await setHomeAssistantToken(value)
      setValue('')
      setState({ kind: 'saved', action: 'set' })
    } catch {
      setState({ kind: 'error' })
    }
  }

  async function handleClear() {
    setState({ kind: 'saving' })
    try {
      await deleteHomeAssistantToken()
      setValue('')
      setState({ kind: 'saved', action: 'clear' })
    } catch {
      setState({ kind: 'error' })
    }
  }

  return (
    <SettingsRow
      label={t('settings.homeAssistantToken.label')}
      description={t('settings.homeAssistantToken.description')}
    >
      <div className="flex items-center gap-2">
        <ChipTextInput
          ariaLabel={t('settings.homeAssistantToken.label')}
          value={value}
          onChange={setValue}
          placeholder={t('settings.homeAssistantToken.placeholder')}
          maxLength={2000}
          required={false}
        />
        <AriaButton
          type="button"
          variant="ghost"
          onClick={() => void handleSave()}
          loading={state.kind === 'saving'}
          disabled={!value.trim()}
        >
          {t('settings.homeAssistantToken.save')}
        </AriaButton>
        <AriaButton type="button" variant="ghost" onClick={() => void handleClear()}>
          {t('settings.homeAssistantToken.clear')}
        </AriaButton>
      </div>
      {state.kind === 'saved' && (
        <Text role="status" variant="caption" className="mt-1">
          {state.action === 'set'
            ? t('settings.homeAssistantToken.saved')
            : t('settings.homeAssistantToken.cleared')}
        </Text>
      )}
      {state.kind === 'error' && (
        <Text role="alert" variant="caption" className="mt-1 text-red-400">
          {t('settings.homeAssistantToken.error')}
        </Text>
      )}
    </SettingsRow>
  )
}

// The YouTube Data API key is a Secret, same write-only shape as
// WeatherApiKeyField above — no paired Setting exists for this feature
// at all (a search query is per-request input, not a stored household
// preference), so this is the feature's entire Settings-page footprint.
function YouTubeApiKeyField() {
  const { t } = useTranslation()
  const [value, setValue] = useState('')
  const [state, setState] = useState<ApiKeyFieldState>({ kind: 'idle' })

  async function handleSave() {
    setState({ kind: 'saving' })
    try {
      await setYouTubeApiKey(value)
      setValue('')
      setState({ kind: 'saved', action: 'set' })
    } catch {
      setState({ kind: 'error' })
    }
  }

  async function handleClear() {
    setState({ kind: 'saving' })
    try {
      await deleteYouTubeApiKey()
      setValue('')
      setState({ kind: 'saved', action: 'clear' })
    } catch {
      setState({ kind: 'error' })
    }
  }

  return (
    <SettingsRow
      label={t('settings.youtubeApiKey.label')}
      description={t('settings.youtubeApiKey.description')}
    >
      <div className="flex items-center gap-2">
        <ChipTextInput
          ariaLabel={t('settings.youtubeApiKey.label')}
          value={value}
          onChange={setValue}
          placeholder={t('settings.youtubeApiKey.placeholder')}
          maxLength={200}
          required={false}
        />
        <AriaButton
          type="button"
          variant="ghost"
          onClick={() => void handleSave()}
          loading={state.kind === 'saving'}
          disabled={!value.trim()}
        >
          {t('settings.youtubeApiKey.save')}
        </AriaButton>
        <AriaButton type="button" variant="ghost" onClick={() => void handleClear()}>
          {t('settings.youtubeApiKey.clear')}
        </AriaButton>
      </div>
      {state.kind === 'saved' && (
        <Text role="status" variant="caption" className="mt-1">
          {state.action === 'set'
            ? t('settings.youtubeApiKey.saved')
            : t('settings.youtubeApiKey.cleared')}
        </Text>
      )}
      {state.kind === 'error' && (
        <Text role="alert" variant="caption" className="mt-1 text-red-400">
          {t('settings.youtubeApiKey.error')}
        </Text>
      )}
    </SettingsRow>
  )
}

// Reads the one-shot `?spotify=connected|error` flag GET /api/v1/spotify/
// callback's redirect leaves on the URL, then strips it — a lazy useState
// initializer so it's captured exactly once from the page's initial load
// (not re-read on every render), mirroring how a one-time query param is
// meant to be consumed. Native URL/URLSearchParams rather than
// react-router's useSearchParams: this is the only place in the app that
// needs it, so adding a new dependency on the router's search-param state
// (and its own re-render semantics) here would be more machinery than a
// single strip-and-forget read needs.
function useSpotifyCallbackFlag(): 'connected' | 'error' | null {
  const [flag] = useState<'connected' | 'error' | null>(() => {
    const value = new URLSearchParams(window.location.search).get('spotify')
    return value === 'connected' || value === 'error' ? value : null
  })

  useEffect(() => {
    if (!flag) return
    const url = new URL(window.location.href)
    url.searchParams.delete('spotify')
    window.history.replaceState({}, '', url)
  }, [flag])

  return flag
}

// The Spotify app's client ID/secret (Secrets, same write-only shape as
// WeatherApiKeyField above) plus the OAuth "Connect"/"Disconnect" action
// itself — genuinely more than a single SettingsRow control, since this
// feature has three distinct states (not configured / configured but not
// connected / connected) rather than one value to edit. "Connect" is a
// real full-page navigation (GET /api/v1/spotify/authorize's URL, then
// Spotify's own consent screen, then back to this same page via
// GET /api/v1/spotify/callback's redirect) — not an API call this
// component can await, so it deliberately doesn't go through
// useSettings' save flow at all.
function SpotifySettingsSection() {
  const { t } = useTranslation()
  const { statusState, refetch } = useSpotifyStatus()
  const callbackFlag = useSpotifyCallbackFlag()
  const [clientId, setClientId] = useState('')
  const [clientSecret, setClientSecret] = useState('')
  const [credentialsState, setCredentialsState] = useState<ApiKeyFieldState>({ kind: 'idle' })
  const [connecting, setConnecting] = useState(false)
  const [connectError, setConnectError] = useState(false)

  useEffect(() => {
    if (!callbackFlag) return
    setConnectError(callbackFlag === 'error')
    refetch()
  }, [callbackFlag, refetch])

  async function handleSaveCredentials() {
    setCredentialsState({ kind: 'saving' })
    try {
      await setSpotifyCredentials(clientId, clientSecret)
      setClientId('')
      setClientSecret('')
      setCredentialsState({ kind: 'saved', action: 'set' })
      refetch()
    } catch {
      setCredentialsState({ kind: 'error' })
    }
  }

  async function handleClearCredentials() {
    setCredentialsState({ kind: 'saving' })
    try {
      await deleteSpotifyCredentials()
      setClientId('')
      setClientSecret('')
      setCredentialsState({ kind: 'saved', action: 'clear' })
      refetch()
    } catch {
      setCredentialsState({ kind: 'error' })
    }
  }

  async function handleConnect() {
    setConnecting(true)
    setConnectError(false)
    try {
      const { authorize_url: authorizeUrl } = await fetchSpotifyAuthorizeUrl()
      window.location.href = authorizeUrl
    } catch {
      setConnecting(false)
      setConnectError(true)
    }
  }

  async function handleDisconnect() {
    await disconnectSpotify()
    refetch()
  }

  const status = statusState.kind === 'success' ? statusState.data : null

  return (
    <div
      className="py-5"
      style={{ borderBottom: '1px solid oklch(0.4 0.06 var(--aria-h1) / 0.25)' }}
    >
      <div className="mb-3">
        <div className="text-base font-semibold" style={{ color: 'var(--aria-text0)' }}>
          {t('settings.spotify.label')}
        </div>
        <div className="mt-0.5 text-[13px]" style={{ color: 'var(--aria-muted0)' }}>
          {t('settings.spotify.description')}
        </div>
      </div>

      {status && (
        <Text variant="caption" className="mb-2">
          {status.connected
            ? t('settings.spotify.statusConnected')
            : status.configured
              ? t('settings.spotify.statusConfiguredNotConnected')
              : t('settings.spotify.statusNotConfigured')}
        </Text>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <ChipTextInput
          ariaLabel={t('settings.spotify.clientIdLabel')}
          value={clientId}
          onChange={setClientId}
          placeholder={t('settings.spotify.clientIdPlaceholder')}
          maxLength={200}
          required={false}
        />
        <ChipTextInput
          ariaLabel={t('settings.spotify.clientSecretLabel')}
          value={clientSecret}
          onChange={setClientSecret}
          placeholder={t('settings.spotify.clientSecretPlaceholder')}
          maxLength={200}
          required={false}
        />
        <AriaButton
          type="button"
          variant="ghost"
          onClick={() => void handleSaveCredentials()}
          loading={credentialsState.kind === 'saving'}
          disabled={!clientId.trim() || !clientSecret.trim()}
        >
          {t('settings.spotify.saveCredentials')}
        </AriaButton>
        <AriaButton type="button" variant="ghost" onClick={() => void handleClearCredentials()}>
          {t('settings.spotify.clearCredentials')}
        </AriaButton>
      </div>

      {credentialsState.kind === 'saved' && (
        <Text role="status" variant="caption" className="mt-1">
          {credentialsState.action === 'set'
            ? t('settings.spotify.credentialsSaved')
            : t('settings.spotify.credentialsCleared')}
        </Text>
      )}
      {credentialsState.kind === 'error' && (
        <Text role="alert" variant="caption" className="mt-1 text-red-400">
          {t('settings.spotify.credentialsError')}
        </Text>
      )}

      <div className="mt-3 flex items-center gap-3">
        {status?.configured && !status.connected && (
          <AriaButton type="button" onClick={() => void handleConnect()} loading={connecting}>
            {t('settings.spotify.connect')}
          </AriaButton>
        )}
        {status?.connected && (
          <AriaButton type="button" variant="ghost" onClick={() => void handleDisconnect()}>
            {t('settings.spotify.disconnect')}
          </AriaButton>
        )}
        {connectError && (
          <Text role="alert" variant="caption" className="text-red-400">
            {t('settings.spotify.connectError')}
          </Text>
        )}
      </div>
    </div>
  )
}

// The active household member's own personal overrides
// (037_User_Profiles) — theme/TTS voice/language layered on top of the
// household-wide settings the big form above manages. A separate save
// action against PUT /api/v1/users/me/settings, not folded into
// handleSubmit's own PATCH /api/v1/settings — the two write to
// genuinely different places (see api/settings.ts's fetchSettings own
// comment on the overlay). Renders nothing when nobody's logged in; the
// ProfileSwitcher in the corner is how a household member gets here.
function MyProfileSection() {
  const { t } = useTranslation()
  const { state: authState } = useUserAuthContext()
  const [loaded, setLoaded] = useState(false)
  const [themeDraft, setThemeDraft] = useState('')
  const [ttsVoiceDraft, setTtsVoiceDraft] = useState('')
  const [languageDraft, setLanguageDraft] = useState('')
  const [saveState, setSaveState] = useState<ApiKeyFieldState>({ kind: 'idle' })

  const authenticated = authState.kind === 'ready' && authState.authenticated
  // The active user's id (not the whole object) is what should
  // re-trigger the fetch below — switching profiles must reload, but a
  // display_name/avatar_color edit elsewhere shouldn't refetch.
  const activeUserId = authState.kind === 'ready' ? (authState.user?.id ?? null) : null

  useEffect(() => {
    if (!authenticated) return
    setLoaded(false)
    fetchCurrentUserSettings()
      .then((data) => {
        setThemeDraft(data.theme ?? '')
        setTtsVoiceDraft(data.tts_voice ?? '')
        setLanguageDraft(data.default_language ?? '')
        setLoaded(true)
      })
      .catch(() => setSaveState({ kind: 'error' }))
  }, [authenticated, activeUserId])

  if (!authenticated) return null

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setSaveState({ kind: 'saving' })
    const trimmedTtsVoice = ttsVoiceDraft.trim()
    const trimmedLanguage = languageDraft.trim()
    updateCurrentUserSettings({
      theme: themeDraft ? (themeDraft as ThemePreference) : null,
      tts_voice: trimmedTtsVoice ? trimmedTtsVoice : null,
      default_language: trimmedLanguage ? trimmedLanguage : null,
    })
      .then(() => setSaveState({ kind: 'saved', action: 'set' }))
      .catch(() => setSaveState({ kind: 'error' }))
  }

  const THEME_OVERRIDE_OPTIONS = [
    { value: '', label: t('settings.myProfile.useHouseholdDefault') },
    { value: 'system', label: t('common.theme.system') },
    { value: 'light', label: t('common.theme.light') },
    { value: 'dark', label: t('common.theme.dark') },
  ]

  return (
    <div className="mt-10">
      <Heading level={2} className="mb-1">
        {t('settings.myProfile.title', {
          name: authState.kind === 'ready' ? (authState.user?.display_name ?? '') : '',
        })}
      </Heading>
      <Text variant="muted" className="mb-2">
        {t('settings.myProfile.description')}
      </Text>

      {!loaded && (
        <div className="space-y-3 py-4" role="status">
          <span className="sr-only">{t('settings.loadingSrOnly')}</span>
          <Skeleton className="h-9 w-full" />
        </div>
      )}

      {loaded && (
        <form onSubmit={handleSubmit}>
          <SettingsRow
            label={t('settings.myProfile.theme.label')}
            description={t('settings.myProfile.theme.description')}
          >
            <ChipSelect
              ariaLabel={t('settings.myProfile.theme.label')}
              options={THEME_OVERRIDE_OPTIONS}
              value={themeDraft}
              onChange={setThemeDraft}
            />
          </SettingsRow>

          <SettingsRow
            label={t('settings.myProfile.ttsVoice.label')}
            description={t('settings.myProfile.ttsVoice.description')}
          >
            <ChipTextInput
              ariaLabel={t('settings.myProfile.ttsVoice.label')}
              value={ttsVoiceDraft}
              onChange={setTtsVoiceDraft}
              maxLength={64}
              placeholder={t('settings.myProfile.useHouseholdDefault')}
              required={false}
            />
          </SettingsRow>

          <SettingsRow
            label={t('settings.myProfile.language.label')}
            description={t('settings.myProfile.language.description')}
          >
            <ChipTextInput
              ariaLabel={t('settings.myProfile.language.label')}
              value={languageDraft}
              onChange={setLanguageDraft}
              maxLength={10}
              placeholder={t('settings.myProfile.useHouseholdDefault')}
              required={false}
            />
          </SettingsRow>

          <div className="mt-6 flex items-center gap-3">
            <AriaButton type="submit" loading={saveState.kind === 'saving'}>
              {t('common.save')}
            </AriaButton>
            {saveState.kind === 'saved' && (
              <Text role="status" style={{ color: 'var(--aria-muted0)' }}>
                {t('common.saved')}
              </Text>
            )}
            {saveState.kind === 'error' && (
              <Text role="alert" className="text-red-400">
                {t('settings.saveError')}
              </Text>
            )}
          </div>
        </form>
      )}
    </div>
  )
}

export function SettingsPage() {
  const { t } = useTranslation()
  const { state, saveState, save } = useSettings()
  const appearance = useAppearance()
  const theme = useTheme()
  const [appNameDraft, setAppNameDraft] = useState('')
  const [themeDraft, setThemeDraft] = useState<ThemePreference>('system')
  const [wakeWordModelDraft, setWakeWordModelDraft] = useState<WakeWordModel>('hey_jarvis')
  const [wakeWordSensitivityDraft, setWakeWordSensitivityDraft] = useState(0.5)
  const [wakeWordEnabledDraft, setWakeWordEnabledDraft] = useState(true)
  const [browserWakeWordEnabledDraft, setBrowserWakeWordEnabledDraft] = useState(false)
  const [sttEnabledDraft, setSttEnabledDraft] = useState(true)
  const [sttModelDraft, setSttModelDraft] = useState<SttModel>('tiny.en')
  const [languageDraft, setLanguageDraft] = useState('')
  const [ttsEnabledDraft, setTtsEnabledDraft] = useState(true)
  const [ttsVoiceDraft, setTtsVoiceDraft] = useState('')
  const [icsUrlDraft, setIcsUrlDraft] = useState('')
  const [photoFrameEnabledDraft, setPhotoFrameEnabledDraft] = useState(true)
  const [weatherLocationDraft, setWeatherLocationDraft] = useState('')
  const [newsFeedUrlDraft, setNewsFeedUrlDraft] = useState('')
  const [homeAssistantBaseUrlDraft, setHomeAssistantBaseUrlDraft] = useState('')
  const [dashboardLayoutDraft, setDashboardLayoutDraft] =
    useState<DashboardLayoutItem[]>(DEFAULT_DASHBOARD_LAYOUT)

  useEffect(() => {
    if (state.kind === 'success') {
      setAppNameDraft(state.data.app_name)
      setThemeDraft(state.data.default_theme)
      setWakeWordModelDraft(state.data.wake_word_model)
      setWakeWordSensitivityDraft(state.data.wake_word_sensitivity)
      setWakeWordEnabledDraft(state.data.wake_word_enabled)
      setBrowserWakeWordEnabledDraft(state.data.browser_wake_word_enabled)
      setSttEnabledDraft(state.data.stt_enabled)
      setSttModelDraft(state.data.stt_model)
      setLanguageDraft(state.data.default_language)
      setTtsEnabledDraft(state.data.tts_enabled)
      setTtsVoiceDraft(state.data.tts_voice)
      setIcsUrlDraft(state.data.google_calendar_ics_url ?? '')
      setPhotoFrameEnabledDraft(state.data.photo_frame_enabled)
      setWeatherLocationDraft(state.data.weather_location ?? '')
      setNewsFeedUrlDraft(state.data.news_feed_url ?? '')
      setHomeAssistantBaseUrlDraft(state.data.homeassistant_base_url ?? '')
      setDashboardLayoutDraft(state.data.dashboard_layout)
    }
  }, [state])

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const trimmedIcsUrl = icsUrlDraft.trim()
    const trimmedWeatherLocation = weatherLocationDraft.trim()
    const trimmedNewsFeedUrl = newsFeedUrlDraft.trim()
    const trimmedHomeAssistantBaseUrl = homeAssistantBaseUrlDraft.trim()
    void save({
      app_name: appNameDraft,
      default_theme: themeDraft,
      wake_word_model: wakeWordModelDraft,
      wake_word_sensitivity: wakeWordSensitivityDraft,
      wake_word_enabled: wakeWordEnabledDraft,
      browser_wake_word_enabled: browserWakeWordEnabledDraft,
      stt_enabled: sttEnabledDraft,
      stt_model: sttModelDraft,
      default_language: languageDraft,
      tts_enabled: ttsEnabledDraft,
      tts_voice: ttsVoiceDraft,
      // An empty field means "clear it" (a real null), not "leave
      // unchanged" — see SettingsUpdate's own field comment.
      google_calendar_ics_url: trimmedIcsUrl ? trimmedIcsUrl : null,
      photo_frame_enabled: photoFrameEnabledDraft,
      weather_location: trimmedWeatherLocation ? trimmedWeatherLocation : null,
      news_feed_url: trimmedNewsFeedUrl ? trimmedNewsFeedUrl : null,
      homeassistant_base_url: trimmedHomeAssistantBaseUrl ? trimmedHomeAssistantBaseUrl : null,
      dashboard_layout: dashboardLayoutDraft,
    })
  }

  // Live-applies immediately (mirrors AppearanceProvider's controls below)
  // instead of waiting for Save — there's no separate always-visible
  // light/dark toggle button in the Aria kiosk surface (see app/AppShell.tsx),
  // so this select is the one place that choice is made in real time.
  // 'system' still saves to the backend default via handleSubmit; it isn't
  // re-derived from the OS preference live here.
  function handleThemeChange(value: ThemePreference) {
    setThemeDraft(value)
    if (value === 'light' || value === 'dark') theme.setTheme(value)
  }

  const THEME_OPTIONS: { value: ThemePreference; label: string }[] = [
    { value: 'system', label: t('common.theme.system') },
    { value: 'light', label: t('common.theme.light') },
    { value: 'dark', label: t('common.theme.dark') },
  ]

  // Only the four pretrained openWakeWord models exist today — none matches
  // an arbitrary assistant name, so this (not a free-text wake phrase) is
  // the real choice being made. See docs/features/031_Voice_Settings.md.
  const WAKE_WORD_OPTIONS: { value: WakeWordModel; label: string }[] = [
    { value: 'hey_jarvis', label: t('settings.wakeWord.heyJarvis') },
    { value: 'hey_mycroft', label: t('settings.wakeWord.heyMycroft') },
    { value: 'alexa', label: t('settings.wakeWord.alexa') },
    { value: 'hey_rhasspy', label: t('settings.wakeWord.heyRhasspy') },
  ]

  const LISTENING_MODE_OPTIONS = [
    { value: 'true', label: t('settings.listeningMode.always') },
    { value: 'false', label: t('settings.listeningMode.pushToTalk') },
  ]

  const ENABLED_OPTIONS = [
    { value: 'true', label: t('common.enabled') },
    { value: 'false', label: t('common.disabled') },
  ]

  // A curated subset of whisper.cpp's model catalog — see
  // backend/app/core/config.py's SttModel for why medium/large aren't offered.
  const STT_MODEL_OPTIONS: { value: SttModel; label: string }[] = [
    { value: 'tiny.en', label: t('settings.sttModel.tinyEn') },
    { value: 'tiny', label: t('settings.sttModel.tiny') },
    { value: 'base.en', label: t('settings.sttModel.baseEn') },
    { value: 'base', label: t('settings.sttModel.base') },
    { value: 'small.en', label: t('settings.sttModel.smallEn') },
    { value: 'small', label: t('settings.sttModel.small') },
  ]

  // Recommended voices for whatever language is currently drafted in this
  // form (not the dashboard's own active display language) — see
  // i18n/translations.ts's RECOMMENDED_TTS_VOICES. `languageDraft` is
  // guarded defensively (not just typed as always-a-string): it mirrors
  // whatever GET /api/v1/settings returned, and a stale/partial response
  // shouldn't be able to crash the whole page.
  const recommendedVoices =
    RECOMMENDED_TTS_VOICES[(languageDraft || '').split('-')[0]?.toLowerCase() ?? '']

  const COLOR_THEME_OPTIONS = COLOR_THEMES.map((value) => ({
    value,
    label: t(COLOR_THEME_LABEL_KEY[value]),
  }))
  const GLOW_OPTIONS = GLOW_INTENSITIES.map((value) => ({
    value,
    label: t(GLOW_INTENSITY_LABEL_KEY[value]),
  }))
  const MOTION_OPTIONS = MOTION_ENERGIES.map((value) => ({
    value,
    label: t(MOTION_ENERGY_LABEL_KEY[value]),
  }))

  return (
    <VoiceSurface>
      <div className="absolute right-5 top-5 z-20 flex items-center gap-2">
        <ProfileSwitcher />
        <NotificationBell />
        <FallbackNav />
      </div>

      <div className="relative z-10 mx-auto w-full max-w-[900px] flex-1 overflow-y-auto px-[60px] py-12">
        <h1 className="mb-1.5 text-[27px] font-bold tracking-[-0.01em]">{t('settings.title')}</h1>
        <Text style={{ color: 'var(--aria-muted0)' }} className="mb-8">
          {t('settings.subtitle', { wakeWord: state.kind === 'success' ? state.data.wake_word : '' })}
        </Text>

        {state.kind === 'loading' && (
          <div className="space-y-3" role="status">
            <span className="sr-only">{t('settings.loadingSrOnly')}</span>
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        )}

        {state.kind === 'error' && (
          <p className="text-red-400" role="alert">
            {t('settings.loadError')}
          </p>
        )}

        {state.kind === 'success' && (
          <form onSubmit={handleSubmit} noValidate>
            <SettingsRow
              label={t('settings.assistantName.label')}
              description={t('settings.assistantName.description')}
            >
              <ChipTextInput
                ariaLabel={t('settings.assistantName.label')}
                value={appNameDraft}
                onChange={setAppNameDraft}
                maxLength={64}
              />
            </SettingsRow>

            <SettingsRow label={t('settings.theme.label')} description={t('settings.theme.description')}>
              <ChipSelect
                ariaLabel={t('settings.theme.label')}
                options={THEME_OPTIONS}
                value={themeDraft}
                onChange={handleThemeChange}
              />
            </SettingsRow>

            <SettingsRow
              label={t('settings.wakeWord.label')}
              description={t('settings.wakeWord.description')}
            >
              <ChipSelect
                ariaLabel={t('settings.wakeWord.label')}
                options={WAKE_WORD_OPTIONS}
                value={wakeWordModelDraft}
                onChange={setWakeWordModelDraft}
              />
            </SettingsRow>

            <SettingsRow
              label={t('settings.sensitivity.label')}
              description={t('settings.sensitivity.description')}
            >
              <div className="flex items-center gap-3">
                <input
                  type="range"
                  aria-label={t('settings.sensitivity.label')}
                  min={0}
                  max={1}
                  step={0.05}
                  value={wakeWordSensitivityDraft}
                  onChange={(event) => setWakeWordSensitivityDraft(Number(event.target.value))}
                  className="w-28 accent-brand-500"
                />
                <span className="w-10 text-sm font-semibold" style={{ color: 'var(--aria-text0)' }}>
                  {Math.round(wakeWordSensitivityDraft * 100)}%
                </span>
              </div>
            </SettingsRow>

            <SettingsRow
              label={t('settings.listeningMode.label')}
              description={t('settings.listeningMode.description')}
            >
              <ChipSelect
                ariaLabel={t('settings.listeningMode.label')}
                options={LISTENING_MODE_OPTIONS}
                value={wakeWordEnabledDraft ? 'true' : 'false'}
                onChange={(value) => setWakeWordEnabledDraft(value === 'true')}
              />
            </SettingsRow>

            <SettingsRow
              label={t('settings.browserWakeWord.label')}
              description={t('settings.browserWakeWord.description')}
            >
              <ChipSelect
                ariaLabel={t('settings.browserWakeWord.label')}
                options={ENABLED_OPTIONS}
                value={browserWakeWordEnabledDraft ? 'true' : 'false'}
                onChange={(value) => setBrowserWakeWordEnabledDraft(value === 'true')}
              />
            </SettingsRow>

            <SettingsRow label={t('settings.stt.label')} description={t('settings.stt.description')}>
              <ChipSelect
                ariaLabel={t('settings.stt.label')}
                options={ENABLED_OPTIONS}
                value={sttEnabledDraft ? 'true' : 'false'}
                onChange={(value) => setSttEnabledDraft(value === 'true')}
              />
            </SettingsRow>

            <SettingsRow
              label={t('settings.sttModel.label')}
              description={t('settings.sttModel.description')}
            >
              <ChipSelect
                ariaLabel={t('settings.sttModel.label')}
                options={STT_MODEL_OPTIONS}
                value={sttModelDraft}
                onChange={setSttModelDraft}
              />
            </SettingsRow>

            <SettingsRow
              label={t('settings.language.label')}
              description={t('settings.language.description')}
            >
              <ChipTextInput
                ariaLabel={t('settings.language.label')}
                value={languageDraft}
                onChange={setLanguageDraft}
                maxLength={16}
              />
            </SettingsRow>

            <SettingsRow label={t('settings.tts.label')} description={t('settings.tts.description')}>
              <ChipSelect
                ariaLabel={t('settings.tts.label')}
                options={ENABLED_OPTIONS}
                value={ttsEnabledDraft ? 'true' : 'false'}
                onChange={(value) => setTtsEnabledDraft(value === 'true')}
              />
            </SettingsRow>

            <SettingsRow
              label={t('settings.ttsVoice.label')}
              description={
                recommendedVoices
                  ? `${t('settings.ttsVoice.description')} ${t('settings.ttsVoice.recommended', { voices: recommendedVoices.join(', ') })}`
                  : t('settings.ttsVoice.description')
              }
            >
              <ChipTextInput
                ariaLabel={t('settings.ttsVoice.label')}
                value={ttsVoiceDraft}
                onChange={setTtsVoiceDraft}
                maxLength={64}
              />
            </SettingsRow>

            <SettingsRow
              label={t('settings.googleCalendarIcsUrl.label')}
              description={t('settings.googleCalendarIcsUrl.description')}
            >
              <ChipTextInput
                ariaLabel={t('settings.googleCalendarIcsUrl.label')}
                value={icsUrlDraft}
                onChange={setIcsUrlDraft}
                placeholder={t('settings.googleCalendarIcsUrl.placeholder')}
                maxLength={500}
                type="url"
                required={false}
              />
            </SettingsRow>

            <SettingsRow
              label={t('settings.weatherLocation.label')}
              description={t('settings.weatherLocation.description')}
            >
              <ChipTextInput
                ariaLabel={t('settings.weatherLocation.label')}
                value={weatherLocationDraft}
                onChange={setWeatherLocationDraft}
                placeholder={t('settings.weatherLocation.placeholder')}
                maxLength={200}
                required={false}
              />
            </SettingsRow>

            <WeatherApiKeyField />

            <SettingsRow
              label={t('settings.newsFeedUrl.label')}
              description={t('settings.newsFeedUrl.description')}
            >
              <ChipTextInput
                ariaLabel={t('settings.newsFeedUrl.label')}
                value={newsFeedUrlDraft}
                onChange={setNewsFeedUrlDraft}
                placeholder={t('settings.newsFeedUrl.placeholder')}
                maxLength={500}
                type="url"
                required={false}
              />
            </SettingsRow>

            <SettingsRow
              label={t('settings.homeAssistantBaseUrl.label')}
              description={t('settings.homeAssistantBaseUrl.description')}
            >
              <ChipTextInput
                ariaLabel={t('settings.homeAssistantBaseUrl.label')}
                value={homeAssistantBaseUrlDraft}
                onChange={setHomeAssistantBaseUrlDraft}
                placeholder={t('settings.homeAssistantBaseUrl.placeholder')}
                maxLength={500}
                type="url"
                required={false}
              />
            </SettingsRow>

            <HomeAssistantTokenField />

            <SpotifySettingsSection />

            <YouTubeApiKeyField />

            <SettingsRow
              label={t('settings.photoFrame.label')}
              description={t('settings.photoFrame.description')}
            >
              <ChipSelect
                ariaLabel={t('settings.photoFrame.label')}
                options={ENABLED_OPTIONS}
                value={photoFrameEnabledDraft ? 'true' : 'false'}
                onChange={(value) => setPhotoFrameEnabledDraft(value === 'true')}
              />
            </SettingsRow>

            <DashboardLayoutSection
              value={dashboardLayoutDraft}
              onChange={setDashboardLayoutDraft}
            />

            <SettingsRow
              label={t('settings.colorTheme.label')}
              description={t('settings.colorTheme.description')}
            >
              <ChipSelect
                ariaLabel={t('settings.colorTheme.label')}
                options={COLOR_THEME_OPTIONS}
                value={appearance.colorTheme}
                onChange={(value) => appearance.setColorTheme(value as ColorTheme)}
              />
            </SettingsRow>

            <SettingsRow
              label={t('settings.glowIntensity.label')}
              description={t('settings.glowIntensity.description')}
            >
              <ChipSelect
                ariaLabel={t('settings.glowIntensity.label')}
                options={GLOW_OPTIONS}
                value={appearance.glowIntensity}
                onChange={(value) => appearance.setGlowIntensity(value as GlowIntensity)}
              />
            </SettingsRow>

            <SettingsRow
              label={t('settings.motionEnergy.label')}
              description={t('settings.motionEnergy.description')}
            >
              <ChipSelect
                ariaLabel={t('settings.motionEnergy.label')}
                options={MOTION_OPTIONS}
                value={appearance.motionEnergy}
                onChange={(value) => appearance.setMotionEnergy(value as MotionEnergy)}
              />
            </SettingsRow>

            <div className="mt-6 flex items-center gap-3">
              <AriaButton type="submit" loading={saveState.kind === 'saving'}>
                {t('common.save')}
              </AriaButton>
              {saveState.kind === 'success' && (
                <Text role="status" style={{ color: 'var(--aria-muted0)' }}>
                  {t('common.saved')}
                </Text>
              )}
              {saveState.kind === 'error' && (
                <Text role="alert" className="text-red-400">
                  {t('settings.saveError')}
                </Text>
              )}
            </div>
          </form>
        )}

        <MyProfileSection />

        <div className="mt-4">
          <LinkButton to="/onboarding" variant="ghost" size="sm">
            {t('settings.runSetupAgain')}
          </LinkButton>
        </div>
      </div>
    </VoiceSurface>
  )
}
