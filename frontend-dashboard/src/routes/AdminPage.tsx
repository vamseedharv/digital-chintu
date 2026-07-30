import { useEffect, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import { Activity, DatabaseBackup, Lock, LogOut, Puzzle, ScrollText, Users, X } from 'lucide-react'
import { Link } from 'react-router'
import {
  downloadBackup,
  fetchAdminLogs,
  fetchAdminMetrics,
  fetchAdminOverview,
  restoreBackup,
  updateAdminLogLevel,
} from '../api/admin'
import type { AdminMetricsResponse, AdminOverviewResponse, LogEntry } from '../api/admin'
import { fetchDetailedHealth } from '../api/health'
import type { DetailedHealthResponse } from '../api/health'
import { fetchPlugins } from '../api/plugins'
import type { PluginInfo } from '../api/plugins'
import { useAdminAuthContext } from '../admin/useAdminAuthContext'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { Heading } from '../components/ui/Heading'
import { Skeleton } from '../components/ui/Skeleton'
import { Text } from '../components/ui/Text'
import { VoiceSurface } from '../components/voice/VoiceSurface'
import { useTranslation } from '../i18n/useTranslation'

const CLOSE_BUTTON_CLASSES =
  'absolute right-5 top-5 z-20 flex h-10 w-10 items-center justify-center rounded-full backdrop-blur-md transition-colors hover:bg-white/10'
const CLOSE_BUTTON_STYLE = {
  border: '1px solid oklch(0.5 0.14 var(--aria-h1) / 0.5)',
  background: 'oklch(0.15 0.02 265 / 0.5)',
  color: 'var(--aria-text0)',
}

function AdminLoginForm() {
  const { t } = useTranslation()
  const { login } = useAdminAuthContext()
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(false)

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSubmitting(true)
    setError(false)
    login(password)
      .catch(() => setError(true))
      .finally(() => setSubmitting(false))
  }

  return (
    <Card className="w-full max-w-sm">
      <Heading level={2} className="mb-1">
        {t('admin.login.title')}
      </Heading>
      <Text variant="muted" className="mb-4">
        {t('admin.login.description')}
      </Text>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <label htmlFor="admin-password" className="sr-only">
          {t('admin.login.passwordLabel')}
        </label>
        <input
          id="admin-password"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          placeholder={t('admin.login.passwordLabel')}
          autoComplete="current-password"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-50"
        />
        {error && (
          <Text role="alert" className="text-red-500 dark:text-red-400">
            {t('admin.login.error')}
          </Text>
        )}
        <Button type="submit" loading={submitting} disabled={!password.trim()}>
          {t('admin.login.submit')}
        </Button>
      </form>
    </Card>
  )
}

function OverviewSection() {
  const { t } = useTranslation()
  const [overview, setOverview] = useState<AdminOverviewResponse | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    fetchAdminOverview()
      .then((data) => {
        if (!cancelled) setOverview(data)
      })
      .catch(() => {
        if (!cancelled) setFailed(true)
      })
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <Card>
      <Heading level={2} className="mb-3">
        {t('admin.overview.title')}
      </Heading>

      {failed && <Text variant="muted">{t('admin.overview.loadError')}</Text>}

      {!failed && !overview && (
        <div className="space-y-2">
          <Skeleton className="h-4 w-40" />
          <Skeleton className="h-4 w-56" />
        </div>
      )}

      {overview && (
        <>
          <dl className="mb-4 grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1.5 text-sm">
            <dt className="text-slate-500 dark:text-slate-400">{t('admin.overview.appName')}</dt>
            <dd>{overview.app_name}</dd>
            <dt className="text-slate-500 dark:text-slate-400">
              {t('admin.overview.environment')}
            </dt>
            <dd>{overview.environment}</dd>
            <dt className="text-slate-500 dark:text-slate-400">{t('admin.overview.debug')}</dt>
            <dd>{overview.debug ? t('common.enabled') : t('common.disabled')}</dd>
          </dl>
          <Heading level={3} className="mb-2">
            {t('admin.overview.featuresTitle')}
          </Heading>
          <ul className="space-y-1.5">
            {overview.features.map((feature) => (
              <li key={feature.name} className="flex items-center justify-between text-sm">
                <span className="capitalize">{feature.name.replace(/_/g, ' ')}</span>
                <span
                  className={
                    feature.available
                      ? 'text-emerald-600 dark:text-emerald-400'
                      : 'text-slate-400 dark:text-slate-500'
                  }
                >
                  {feature.available
                    ? t('admin.overview.configured')
                    : t('admin.overview.notConfigured')}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </Card>
  )
}

function PluginsSection() {
  const { t } = useTranslation()
  const [plugins, setPlugins] = useState<PluginInfo[] | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    fetchPlugins()
      .then((data) => {
        if (!cancelled) setPlugins(data)
      })
      .catch(() => {
        if (!cancelled) setFailed(true)
      })
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <Card>
      <div className="mb-3 flex items-center gap-2">
        <Puzzle className="h-4 w-4" aria-hidden="true" style={{ color: 'var(--aria-muted0)' }} />
        <Heading level={2}>{t('admin.plugins.title')}</Heading>
      </div>

      {failed && <Text variant="muted">{t('admin.plugins.loadError')}</Text>}
      {!failed && plugins && plugins.length === 0 && (
        <Text variant="muted">{t('admin.plugins.empty')}</Text>
      )}
      {!failed && plugins && plugins.length > 0 && (
        <ul className="space-y-1.5">
          {plugins.map((plugin) => (
            <li key={plugin.slug} className="flex items-center justify-between text-sm">
              <span>
                {plugin.name} <span className="text-slate-400">v{plugin.version}</span>
              </span>
              <span
                className={
                  plugin.enabled
                    ? 'text-emerald-600 dark:text-emerald-400'
                    : 'text-slate-400 dark:text-slate-500'
                }
              >
                {plugin.enabled ? t('common.enabled') : t('common.disabled')}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

function BackupRestoreSection() {
  const { t } = useTranslation()
  const [downloading, setDownloading] = useState(false)
  const [downloadError, setDownloadError] = useState(false)
  const [restoring, setRestoring] = useState(false)
  const [restoreError, setRestoreError] = useState(false)
  const [restoredCount, setRestoredCount] = useState<number | null>(null)

  const handleDownload = () => {
    setDownloading(true)
    setDownloadError(false)
    downloadBackup()
      .then((blob) => {
        const url = URL.createObjectURL(blob)
        const link = document.createElement('a')
        link.href = url
        link.download = `digital-chintu-backup-${new Date().toISOString().replace(/[:.]/g, '-')}.zip`
        link.click()
        URL.revokeObjectURL(url)
      })
      .catch(() => setDownloadError(true))
      .finally(() => setDownloading(false))
  }

  const handleRestoreFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    // Restoring replaces the live database and files wholesale — an
    // irreversible, destructive action, so this is the app's one
    // deliberate use of window.confirm() rather than a lighter-weight
    // inline prompt.
    if (!window.confirm(t('admin.backup.restoreConfirm'))) return

    setRestoring(true)
    setRestoreError(false)
    setRestoredCount(null)
    restoreBackup(file)
      .then((response) => {
        setRestoredCount(Object.keys(response.manifest.table_counts).length)
      })
      .catch(() => setRestoreError(true))
      .finally(() => setRestoring(false))
  }

  return (
    <Card>
      <div className="mb-1 flex items-center gap-2">
        <DatabaseBackup
          className="h-4 w-4"
          aria-hidden="true"
          style={{ color: 'var(--aria-muted0)' }}
        />
        <Heading level={2}>{t('admin.backup.title')}</Heading>
      </div>
      <Text variant="muted" className="mb-4">
        {t('admin.backup.description')}
      </Text>

      <div className="flex flex-col gap-3">
        <div>
          <Button type="button" variant="secondary" loading={downloading} onClick={handleDownload}>
            {t('admin.backup.download')}
          </Button>
          {downloadError && (
            <Text role="alert" className="mt-1.5 text-red-500 dark:text-red-400">
              {t('admin.backup.downloadError')}
            </Text>
          )}
        </div>

        <div>
          <label htmlFor="admin-restore-file" className="mb-1.5 block text-sm">
            {t('admin.backup.restoreLabel')}
          </label>
          <input
            id="admin-restore-file"
            type="file"
            accept=".zip"
            disabled={restoring}
            onChange={handleRestoreFileChange}
            className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-brand-500 file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-white hover:file:bg-brand-600 dark:text-slate-300"
          />
          {restoring && (
            <Text variant="muted" className="mt-1.5">
              {t('admin.backup.restoring')}
            </Text>
          )}
          {restoreError && (
            <Text role="alert" className="mt-1.5 text-red-500 dark:text-red-400">
              {t('admin.backup.restoreError')}
            </Text>
          )}
          {restoredCount !== null && (
            <Text className="mt-1.5 text-emerald-600 dark:text-emerald-400">
              {t('admin.backup.restoreSuccess', { count: String(restoredCount) })}
            </Text>
          )}
        </div>
      </div>
    </Card>
  )
}

const LOG_LEVELS = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'] as const

const LEVEL_COLOR_CLASSES: Record<string, string> = {
  DEBUG: 'text-slate-400 dark:text-slate-500',
  INFO: 'text-sky-600 dark:text-sky-400',
  WARNING: 'text-amber-600 dark:text-amber-400',
  ERROR: 'text-red-600 dark:text-red-400',
  CRITICAL: 'text-red-700 dark:text-red-300 font-bold',
}

const LOGS_SELECT_CLASSES =
  'rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900 shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-50'

// 043_Logging: GET /admin/logs (recent parsed entries + the process's
// current effective level) and PATCH /admin/logs/level (change that
// level at runtime — process-lifetime only, not persisted, see
// LogService's own docstring). Level here is the *effective* logger
// level (what gets written at all); filterLevel is a separate, purely
// client-driven query of what's *displayed* from what was written.
function LogsSection() {
  const { t } = useTranslation()
  const [entries, setEntries] = useState<LogEntry[] | null>(null)
  const [level, setLevel] = useState<string | null>(null)
  const [filterLevel, setFilterLevel] = useState('')
  const [loadFailed, setLoadFailed] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [levelUpdateFailed, setLevelUpdateFailed] = useState(false)
  const [updatingLevel, setUpdatingLevel] = useState(false)

  const load = (currentFilterLevel: string) => {
    setRefreshing(true)
    setLoadFailed(false)
    fetchAdminLogs({ level: currentFilterLevel || undefined })
      .then((data) => {
        setEntries(data.entries)
        setLevel(data.level)
      })
      .catch(() => setLoadFailed(true))
      .finally(() => setRefreshing(false))
  }

  useEffect(() => {
    load('')
    // Only on mount — filter changes/refresh are triggered explicitly below.
  }, [])

  const handleFilterChange = (event: ChangeEvent<HTMLSelectElement>) => {
    const next = event.target.value
    setFilterLevel(next)
    load(next)
  }

  const handleLevelChange = (event: ChangeEvent<HTMLSelectElement>) => {
    const next = event.target.value
    setUpdatingLevel(true)
    setLevelUpdateFailed(false)
    updateAdminLogLevel(next)
      .then((response) => setLevel(response.level))
      .catch(() => setLevelUpdateFailed(true))
      .finally(() => setUpdatingLevel(false))
  }

  return (
    <Card className="sm:col-span-2">
      <div className="mb-1 flex items-center gap-2">
        <ScrollText
          className="h-4 w-4"
          aria-hidden="true"
          style={{ color: 'var(--aria-muted0)' }}
        />
        <Heading level={2}>{t('admin.logs.title')}</Heading>
      </div>
      <Text variant="muted" className="mb-4">
        {t('admin.logs.description')}
      </Text>

      <div className="mb-3 flex flex-wrap items-center gap-4">
        <label className="flex items-center gap-2 text-sm">
          {t('admin.logs.levelLabel')}
          <select
            value={level ?? ''}
            disabled={level === null || updatingLevel}
            onChange={handleLevelChange}
            className={LOGS_SELECT_CLASSES}
          >
            {level === null && <option value="">…</option>}
            {LOG_LEVELS.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>

        <label className="flex items-center gap-2 text-sm">
          {t('admin.logs.filterLabel')}
          <select value={filterLevel} onChange={handleFilterChange} className={LOGS_SELECT_CLASSES}>
            <option value="">{t('admin.logs.filterAll')}</option>
            {LOG_LEVELS.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>

        <Button
          type="button"
          variant="secondary"
          size="sm"
          loading={refreshing}
          onClick={() => load(filterLevel)}
        >
          {t('admin.logs.refresh')}
        </Button>
      </div>

      {levelUpdateFailed && (
        <Text role="alert" className="mb-2 text-red-500 dark:text-red-400">
          {t('admin.logs.levelUpdateError')}
        </Text>
      )}

      {loadFailed && <Text variant="muted">{t('admin.logs.loadError')}</Text>}

      {!loadFailed && entries === null && (
        <div className="space-y-2">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-3/4" />
        </div>
      )}

      {!loadFailed && entries !== null && entries.length === 0 && (
        <Text variant="muted">{t('admin.logs.empty')}</Text>
      )}

      {!loadFailed && entries !== null && entries.length > 0 && (
        <ul className="max-h-96 space-y-1 overflow-y-auto rounded-lg bg-black/5 p-2 font-mono text-xs dark:bg-white/5">
          {entries.map((entry, index) => (
            <li key={index} className="whitespace-pre-wrap break-words">
              <span className="text-slate-400 dark:text-slate-500">{entry.timestamp}</span>{' '}
              <span className={LEVEL_COLOR_CLASSES[entry.level] ?? ''}>{entry.level}</span>{' '}
              <span className="text-slate-500 dark:text-slate-400">{entry.logger_name}</span>{' '}
              <span>{entry.message}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

const CHECK_LABEL_KEYS: Record<string, string> = {
  database: 'admin.monitoring.check.database',
  scheduler: 'admin.monitoring.check.scheduler',
  disk_space: 'admin.monitoring.check.diskSpace',
}

// 044_Monitoring: combines two independently-authed calls in one
// dashboard section — GET /health/detailed is deliberately public (the
// same posture GET /health already has, so an external monitor can
// reach it without credentials), while GET /admin/metrics is admin-
// gated (the brief's own "surfaced in the Admin Panel" wording frames
// it as a dashboard concern, mirroring /admin/overview's own posture —
// see that endpoint's own module docstring). Both fetched together here
// since an operator looking at "is this instance healthy" naturally
// wants both at once.
function MonitoringSection() {
  const { t } = useTranslation()
  const [health, setHealth] = useState<DetailedHealthResponse | null>(null)
  const [healthFailed, setHealthFailed] = useState(false)
  const [metrics, setMetrics] = useState<AdminMetricsResponse | null>(null)
  const [metricsFailed, setMetricsFailed] = useState(false)
  const [refreshing, setRefreshing] = useState(false)

  const load = () => {
    setRefreshing(true)
    setHealthFailed(false)
    setMetricsFailed(false)
    Promise.all([
      fetchDetailedHealth()
        .then(setHealth)
        .catch(() => setHealthFailed(true)),
      fetchAdminMetrics()
        .then(setMetrics)
        .catch(() => setMetricsFailed(true)),
    ]).finally(() => setRefreshing(false))
  }

  useEffect(() => {
    load()
    // Only on mount — refresh is triggered explicitly below.
  }, [])

  return (
    <Card className="sm:col-span-2">
      <div className="mb-1 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Activity
            className="h-4 w-4"
            aria-hidden="true"
            style={{ color: 'var(--aria-muted0)' }}
          />
          <Heading level={2}>{t('admin.monitoring.title')}</Heading>
        </div>
        <Button type="button" variant="secondary" size="sm" loading={refreshing} onClick={load}>
          {t('admin.monitoring.refresh')}
        </Button>
      </div>
      <Text variant="muted" className="mb-4">
        {t('admin.monitoring.description')}
      </Text>

      <Heading level={3} className="mb-2 text-sm">
        {t('admin.monitoring.checksTitle')}
      </Heading>
      {healthFailed && <Text variant="muted">{t('admin.monitoring.checksLoadError')}</Text>}
      {!healthFailed && health === null && (
        <div className="mb-4 space-y-2">
          <Skeleton className="h-4 w-full" />
        </div>
      )}
      {!healthFailed && health !== null && (
        <ul className="mb-4 space-y-1.5">
          {health.checks.map((check) => (
            <li key={check.name} className="flex items-center justify-between text-sm">
              <span>{t(CHECK_LABEL_KEYS[check.name] ?? check.name)}</span>
              <span
                className={
                  check.healthy
                    ? 'text-emerald-600 dark:text-emerald-400'
                    : 'text-red-600 dark:text-red-400'
                }
              >
                {check.healthy
                  ? t('admin.monitoring.healthy')
                  : (check.detail ?? t('admin.monitoring.unhealthy'))}
              </span>
            </li>
          ))}
        </ul>
      )}

      <Heading level={3} className="mb-2 text-sm">
        {t('admin.monitoring.activityTitle')}
      </Heading>
      {metricsFailed && <Text variant="muted">{t('admin.monitoring.activityLoadError')}</Text>}
      {!metricsFailed && metrics === null && (
        <div className="space-y-2">
          <Skeleton className="h-4 w-full" />
        </div>
      )}
      {!metricsFailed && metrics !== null && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div>
            <Text variant="muted" className="text-xs">
              {t('admin.monitoring.requestsPerMinute')}
            </Text>
            <Text className="text-lg font-semibold">{metrics.requests_per_minute.toFixed(1)}</Text>
          </div>
          <div>
            <Text variant="muted" className="text-xs">
              {t('admin.monitoring.errorsPerMinute')}
            </Text>
            <Text className="text-lg font-semibold">{metrics.errors_per_minute.toFixed(1)}</Text>
          </div>
          <div>
            <Text variant="muted" className="text-xs">
              {t('admin.monitoring.requestsTotal')}
            </Text>
            <Text className="text-lg font-semibold">{metrics.requests_total}</Text>
          </div>
          <div>
            <Text variant="muted" className="text-xs">
              {t('admin.monitoring.errorRate')}
            </Text>
            <Text className="text-lg font-semibold">{(metrics.error_rate * 100).toFixed(1)}%</Text>
          </div>
        </div>
      )}
    </Card>
  )
}

// A clearly-marked extension point — 037_User_Profiles doesn't extend to
// cross-user admin management (its own scope was self-service only, see
// that feature doc's "Non-goals") — so this section deliberately has no
// backend call behind it, unlike Overview/Plugins/LogsSection above.
function ExtensionPointSection({
  icon: Icon,
  title,
  description,
}: {
  icon: typeof Users
  title: string
  description: string
}) {
  return (
    <Card>
      <div className="mb-1 flex items-center gap-2">
        <Icon className="h-4 w-4" aria-hidden="true" style={{ color: 'var(--aria-muted0)' }} />
        <Heading level={2}>{title}</Heading>
      </div>
      <Text variant="muted">{description}</Text>
    </Card>
  )
}

function AdminShell() {
  const { t } = useTranslation()
  const { logout } = useAdminAuthContext()
  const [loggingOut, setLoggingOut] = useState(false)

  const handleLogout = () => {
    setLoggingOut(true)
    logout().finally(() => setLoggingOut(false))
  }

  return (
    <div className="grid w-full max-w-4xl gap-4 sm:grid-cols-2">
      <div className="flex items-center justify-between sm:col-span-2">
        <Heading level={1}>{t('admin.title')}</Heading>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          loading={loggingOut}
          onClick={handleLogout}
        >
          <LogOut className="mr-1.5 h-4 w-4" aria-hidden="true" />
          {t('admin.logout')}
        </Button>
      </div>
      <OverviewSection />
      <PluginsSection />
      <BackupRestoreSection />
      <ExtensionPointSection
        icon={Users}
        title={t('admin.users.title')}
        description={t('admin.users.notYetAvailable')}
      />
      <LogsSection />
      <MonitoringSection />
    </div>
  )
}

// The admin panel (048_Admin_Panel) — a minimal, single-shared-credential
// gate (AdminAuthProvider, mounted around this route in app/router.tsx)
// protecting a system-overview + plugins view, with clearly-marked
// extension points for user/profile management and logs once
// 037_User_Profiles/043_Logging exist. See docs/features/048_Admin_Panel.md's
// "Auth scope decision" for why this is admin-surface-only auth, not a
// repo-wide authentication system.
export function AdminPage() {
  const { t } = useTranslation()
  const { state } = useAdminAuthContext()

  return (
    <VoiceSurface className="items-center">
      <h1 className="sr-only">{t('admin.title')}</h1>
      <Link
        to="/"
        aria-label={t('admin.backToDashboard')}
        className={CLOSE_BUTTON_CLASSES}
        style={CLOSE_BUTTON_STYLE}
      >
        <X className="h-5 w-5" aria-hidden="true" />
      </Link>

      <div className="relative z-10 flex h-full w-full flex-col items-center justify-center overflow-y-auto px-6 py-16">
        {state.kind === 'loading' && <Skeleton className="h-10 w-64" />}

        {state.kind === 'unavailable' && (
          <EmptyState
            icon={Lock}
            title={t('admin.unavailableTitle')}
            description={t('admin.unavailableDescription')}
          />
        )}

        {state.kind === 'error' && (
          <EmptyState
            icon={Lock}
            title={t('admin.errorTitle')}
            description={t('admin.errorDescription')}
          />
        )}

        {state.kind === 'unauthenticated' && <AdminLoginForm />}

        {state.kind === 'authenticated' && <AdminShell />}
      </div>
    </VoiceSurface>
  )
}
