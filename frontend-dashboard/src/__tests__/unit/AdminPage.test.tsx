import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AdminAuthProvider } from '../../admin/AdminAuthProvider'
import { AdminPage } from '../../routes/AdminPage'

interface StubOptions {
  available: boolean
  authenticated?: boolean
  loginSucceeds?: boolean
  downloadSucceeds?: boolean
  restoreSucceeds?: boolean
  logLevel?: string
  logEntries?: {
    timestamp: string
    level: string
    logger_name: string
    request_id: string
    message: string
  }[]
  updateLogLevelSucceeds?: boolean
  health?: {
    status: string
    checks: { name: string; healthy: boolean; detail: string | null }[]
  }
  healthFetchFails?: boolean
  metrics?: {
    uptime_seconds: number
    requests_total: number
    requests_by_status_class: Record<string, number>
    errors_total: number
    error_rate: number
    requests_per_minute: number
    errors_per_minute: number
    window_seconds: number
  }
}

const DEFAULT_HEALTH = {
  status: 'ok',
  checks: [
    { name: 'database', healthy: true, detail: null },
    { name: 'scheduler', healthy: true, detail: null },
    { name: 'disk_space', healthy: true, detail: null },
  ],
}

const DEFAULT_METRICS = {
  uptime_seconds: 120,
  requests_total: 10,
  requests_by_status_class: { '2xx': 10 },
  errors_total: 0,
  error_rate: 0,
  requests_per_minute: 2,
  errors_per_minute: 0,
  window_seconds: 60,
}

function stubFetch(options: StubOptions) {
  let authenticated = options.authenticated ?? false
  let logLevel = options.logLevel ?? 'INFO'

  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      if (url.includes('/api/v1/admin/auth/status')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ available: options.available, authenticated }),
        })
      }
      if (url.includes('/api/v1/admin/auth/login')) {
        if (options.loginSucceeds === false) {
          return Promise.resolve({
            ok: false,
            status: 401,
            json: async () => ({ detail: 'Incorrect password' }),
          })
        }
        authenticated = true
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({ authenticated: true }),
        })
      }
      if (url.includes('/api/v1/admin/auth/logout')) {
        authenticated = false
        return Promise.resolve({ ok: true, status: 204, json: async () => undefined })
      }
      if (url.includes('/api/v1/admin/overview')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            app_name: 'Chintu',
            environment: 'development',
            debug: true,
            features: [
              { name: 'search', available: true },
              { name: 'photo_frame', available: false },
            ],
            plugin_count: 0,
          }),
        })
      }
      if (url.includes('/api/v1/admin/backup/restore')) {
        if (options.restoreSucceeds === false) {
          return Promise.resolve({
            ok: false,
            status: 422,
            json: async () => ({ detail: 'Not a valid zip archive.' }),
          })
        }
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            manifest: {
              format_version: 1,
              created_at: '2026-01-01T00:00:00Z',
              app_version: '0.1.0',
              alembic_revision: '0010',
              table_counts: { settings: 1, reminders: 2 },
              file_count: 1,
            },
            restored_at: '2026-01-01T00:00:01Z',
          }),
        })
      }
      if (url.includes('/api/v1/admin/backup')) {
        if (options.downloadSucceeds === false) {
          return Promise.resolve({ ok: false, status: 500 })
        }
        return Promise.resolve({
          ok: true,
          status: 200,
          blob: async () => new Blob(['fake zip content']),
        })
      }
      if (url.includes('/api/v1/admin/logs/level')) {
        if (options.updateLogLevelSucceeds === false) {
          return Promise.resolve({
            ok: false,
            status: 422,
            json: async () => ({ detail: 'Invalid log level' }),
          })
        }
        logLevel = JSON.parse(String(init?.body ?? '{}')).level as string
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({ level: logLevel }),
        })
      }
      if (url.includes('/api/v1/admin/logs')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            level: logLevel,
            entries: options.logEntries ?? [],
          }),
        })
      }
      if (url.includes('/api/v1/health/detailed')) {
        if (options.healthFetchFails) {
          return Promise.reject(new Error('network error'))
        }
        const health = options.health ?? DEFAULT_HEALTH
        return Promise.resolve({
          ok: health.status === 'ok',
          status: health.status === 'ok' ? 200 : 503,
          json: async () => health,
        })
      }
      if (url.includes('/api/v1/admin/metrics')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => options.metrics ?? DEFAULT_METRICS,
        })
      }
      if (url.includes('/api/v1/plugins')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => [
            { slug: 'demo', name: 'Demo Plugin', version: '1.0.0', enabled: true },
          ],
        })
      }
      return Promise.resolve({ ok: true, json: async () => ({}) })
    }),
  )
}

function renderAdminPage() {
  return render(
    <MemoryRouter>
      <AdminAuthProvider>
        <AdminPage />
      </AdminAuthProvider>
    </MemoryRouter>,
  )
}

describe('AdminPage', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows an unavailable message when the admin panel is not configured', async () => {
    stubFetch({ available: false })

    renderAdminPage()

    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Admin panel isn’t configured' }),
      ).toBeInTheDocument()
    })
  })

  it('shows the login form when configured but not authenticated', async () => {
    stubFetch({ available: true, authenticated: false })

    renderAdminPage()

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Admin sign in' })).toBeInTheDocument()
    })
  })

  it('shows an error message for a wrong password and stays on the login form', async () => {
    const user = userEvent.setup()
    stubFetch({ available: true, authenticated: false, loginSucceeds: false })

    renderAdminPage()

    await waitFor(() => screen.getByLabelText('Admin password'))
    await user.type(screen.getByLabelText('Admin password'), 'wrong')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Incorrect password.')
    })
    expect(screen.getByRole('heading', { name: 'Admin sign in' })).toBeInTheDocument()
  })

  it('shows the overview and plugins after a successful login', async () => {
    const user = userEvent.setup()
    stubFetch({ available: true, authenticated: false, loginSucceeds: true })

    renderAdminPage()

    await waitFor(() => screen.getByLabelText('Admin password'))
    await user.type(screen.getByLabelText('Admin password'), 'hunter2')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => {
      expect(screen.getByText('Chintu')).toBeInTheDocument()
    })
    expect(screen.getByText('Demo Plugin')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Users' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Logs' })).toBeInTheDocument()
  })

  it('already-authenticated on load renders the shell directly', async () => {
    stubFetch({ available: true, authenticated: true })

    renderAdminPage()

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'System overview' })).toBeInTheDocument()
    })
  })

  it('logging out returns to the login form', async () => {
    const user = userEvent.setup()
    stubFetch({ available: true, authenticated: true })

    renderAdminPage()

    await waitFor(() => screen.getByRole('button', { name: /Log out/ }))
    await user.click(screen.getByRole('button', { name: /Log out/ }))

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Admin sign in' })).toBeInTheDocument()
    })
  })

  describe('backup & restore', () => {
    it('downloads a backup archive when the download button is clicked', async () => {
      const user = userEvent.setup()
      stubFetch({ available: true, authenticated: true, downloadSucceeds: true })

      renderAdminPage()

      await waitFor(() => screen.getByRole('button', { name: 'Download backup' }))
      await user.click(screen.getByRole('button', { name: 'Download backup' }))

      await waitFor(() => {
        expect(fetch).toHaveBeenCalledWith(
          expect.stringContaining('/api/v1/admin/backup'),
          expect.objectContaining({ credentials: 'include' }),
        )
      })
      expect(screen.queryByText('Could not create a backup.')).not.toBeInTheDocument()
    })

    it('shows an error when the backup download fails', async () => {
      const user = userEvent.setup()
      stubFetch({ available: true, authenticated: true, downloadSucceeds: false })

      renderAdminPage()

      await waitFor(() => screen.getByRole('button', { name: 'Download backup' }))
      await user.click(screen.getByRole('button', { name: 'Download backup' }))

      await waitFor(() => {
        expect(screen.getByText('Could not create a backup.')).toBeInTheDocument()
      })
    })

    it('restoring a backup asks for confirmation and reports the restored table count', async () => {
      const user = userEvent.setup()
      const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true)
      stubFetch({ available: true, authenticated: true, restoreSucceeds: true })

      renderAdminPage()

      await waitFor(() => screen.getByLabelText('Restore from backup file'))
      const file = new File(['zip bytes'], 'backup.zip', { type: 'application/zip' })
      await user.upload(screen.getByLabelText('Restore from backup file'), file)

      expect(confirmSpy).toHaveBeenCalled()
      await waitFor(() => {
        expect(screen.getByText('Restore complete — 2 tables restored.')).toBeInTheDocument()
      })
      confirmSpy.mockRestore()
    })

    it('does not restore when the confirmation dialog is cancelled', async () => {
      const user = userEvent.setup()
      const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(false)
      stubFetch({ available: true, authenticated: true, restoreSucceeds: true })

      renderAdminPage()

      await waitFor(() => screen.getByLabelText('Restore from backup file'))
      const file = new File(['zip bytes'], 'backup.zip', { type: 'application/zip' })
      await user.upload(screen.getByLabelText('Restore from backup file'), file)

      expect(confirmSpy).toHaveBeenCalled()
      expect(fetch).not.toHaveBeenCalledWith(
        expect.stringContaining('/api/v1/admin/backup/restore'),
        expect.anything(),
      )
      confirmSpy.mockRestore()
    })

    it('shows an error when the restore fails', async () => {
      const user = userEvent.setup()
      const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true)
      stubFetch({ available: true, authenticated: true, restoreSucceeds: false })

      renderAdminPage()

      await waitFor(() => screen.getByLabelText('Restore from backup file'))
      const file = new File(['zip bytes'], 'backup.zip', { type: 'application/zip' })
      await user.upload(screen.getByLabelText('Restore from backup file'), file)

      await waitFor(() => {
        expect(screen.getByText('Could not restore that backup file.')).toBeInTheDocument()
      })
      confirmSpy.mockRestore()
    })
  })

  describe('logs', () => {
    it('shows an empty state when there are no log entries yet', async () => {
      stubFetch({ available: true, authenticated: true, logEntries: [] })

      renderAdminPage()

      await waitFor(() => {
        expect(screen.getByText('No log entries yet.')).toBeInTheDocument()
      })
    })

    it('renders recent log entries once loaded', async () => {
      stubFetch({
        available: true,
        authenticated: true,
        logLevel: 'INFO',
        logEntries: [
          {
            timestamp: '2026-07-30 10:15:23',
            level: 'ERROR',
            logger_name: 'app.services.weather',
            request_id: 'abc123',
            message: 'Fetched weather for London failed',
          },
        ],
      })

      renderAdminPage()

      await waitFor(() => {
        expect(screen.getByText('Fetched weather for London failed')).toBeInTheDocument()
      })
      expect(screen.getByText('app.services.weather')).toBeInTheDocument()
    })

    it('shows an error when loading logs fails', async () => {
      const user = userEvent.setup()
      stubFetch({ available: true, authenticated: true, logEntries: [] })

      renderAdminPage()

      await waitFor(() => screen.getByRole('button', { name: 'Refresh' }))
      vi.mocked(fetch).mockImplementationOnce(() =>
        Promise.resolve({ ok: false, status: 500 } as Response),
      )
      await user.click(screen.getByRole('button', { name: 'Refresh' }))

      await waitFor(() => {
        expect(screen.getByText('Could not load recent logs.')).toBeInTheDocument()
      })
    })

    it('changing the log level calls the update endpoint and reflects the new value', async () => {
      const user = userEvent.setup()
      stubFetch({ available: true, authenticated: true, logLevel: 'INFO', logEntries: [] })

      renderAdminPage()

      // Waits for the select to actually finish loading (not just exist —
      // it's rendered, disabled, while the initial GET is in flight) so
      // selecting an option is guaranteed to fire, not silently no-op on
      // a still-disabled control.
      await waitFor(() => expect(screen.getByLabelText('Log level')).not.toBeDisabled())
      await user.selectOptions(screen.getByLabelText('Log level'), 'DEBUG')

      await waitFor(() => {
        expect(fetch).toHaveBeenCalledWith(
          expect.stringContaining('/api/v1/admin/logs/level'),
          expect.objectContaining({ method: 'PATCH' }),
        )
      })
      expect(screen.getByLabelText('Log level')).toHaveValue('DEBUG')
    })

    it('shows an error when updating the log level fails', async () => {
      const user = userEvent.setup()
      stubFetch({
        available: true,
        authenticated: true,
        logEntries: [],
        updateLogLevelSucceeds: false,
      })

      renderAdminPage()

      // Waits for the select to actually finish loading (not just exist —
      // it's rendered, disabled, while the initial GET is in flight) so
      // selecting an option is guaranteed to fire, not silently no-op on
      // a still-disabled control.
      await waitFor(() => expect(screen.getByLabelText('Log level')).not.toBeDisabled())
      await user.selectOptions(screen.getByLabelText('Log level'), 'DEBUG')

      await waitFor(() => {
        expect(screen.getByText('Could not update the log level.')).toBeInTheDocument()
      })
    })

    it('changing the filter re-fetches with the level query param', async () => {
      const user = userEvent.setup()
      stubFetch({ available: true, authenticated: true, logEntries: [] })

      renderAdminPage()

      await waitFor(() => screen.getByLabelText('Filter'))
      await user.selectOptions(screen.getByLabelText('Filter'), 'ERROR')

      await waitFor(() => {
        expect(fetch).toHaveBeenCalledWith(
          expect.stringContaining('level=ERROR'),
          expect.anything(),
        )
      })
    })
  })

  describe('monitoring', () => {
    it('shows every dependency check as healthy by default', async () => {
      stubFetch({ available: true, authenticated: true })

      renderAdminPage()

      await waitFor(() => {
        expect(screen.getByRole('heading', { name: 'Monitoring' })).toBeInTheDocument()
      })
      const healthyLabels = await screen.findAllByText('Healthy')
      expect(healthyLabels).toHaveLength(3)
    })

    it('shows an unhealthy check with its own detail message', async () => {
      stubFetch({
        available: true,
        authenticated: true,
        health: {
          status: 'degraded',
          checks: [
            { name: 'database', healthy: true, detail: null },
            { name: 'scheduler', healthy: false, detail: 'Scheduler is not running' },
            { name: 'disk_space', healthy: true, detail: null },
          ],
        },
      })

      renderAdminPage()

      await waitFor(() => {
        expect(screen.getByText('Scheduler is not running')).toBeInTheDocument()
      })
    })

    it('shows an error when loading health status fails', async () => {
      stubFetch({ available: true, authenticated: true, healthFetchFails: true })

      renderAdminPage()

      await waitFor(() => {
        expect(screen.getByText('Could not load health status.')).toBeInTheDocument()
      })
    })

    it('renders request-rate metrics once loaded', async () => {
      stubFetch({
        available: true,
        authenticated: true,
        metrics: {
          uptime_seconds: 3600,
          requests_total: 42,
          requests_by_status_class: { '2xx': 40, '4xx': 2 },
          errors_total: 0,
          error_rate: 0,
          requests_per_minute: 5.5,
          errors_per_minute: 0,
          window_seconds: 60,
        },
      })

      renderAdminPage()

      await waitFor(() => {
        expect(screen.getByText('42')).toBeInTheDocument()
      })
      expect(screen.getByText('5.5')).toBeInTheDocument()
      expect(screen.getByText('0.0%')).toBeInTheDocument()
    })

    it('refresh status re-fetches both health and metrics', async () => {
      const user = userEvent.setup()
      stubFetch({ available: true, authenticated: true })

      renderAdminPage()

      await waitFor(() => screen.getByRole('button', { name: 'Refresh status' }))
      const callsBefore = vi.mocked(fetch).mock.calls.length
      await user.click(screen.getByRole('button', { name: 'Refresh status' }))

      await waitFor(() => {
        expect(vi.mocked(fetch).mock.calls.length).toBeGreaterThan(callsBefore)
      })
      expect(fetch).toHaveBeenCalledWith(expect.stringContaining('/api/v1/health/detailed'))
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/v1/admin/metrics'),
        expect.anything(),
      )
    })
  })
})
