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
}

function stubFetch(options: StubOptions) {
  let authenticated = options.authenticated ?? false

  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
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
        expect(
          screen.getByText('Could not restore that backup file.'),
        ).toBeInTheDocument()
      })
      confirmSpy.mockRestore()
    })
  })
})
