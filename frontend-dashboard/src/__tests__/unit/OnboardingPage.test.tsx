import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { OnboardingPage } from '../../routes/OnboardingPage'
import { AppearanceProvider } from '../../theme/AppearanceProvider'
import { ThemeProvider } from '../../theme/ThemeProvider'

function renderPage() {
  const router = createMemoryRouter(
    [
      { path: '/onboarding', element: <OnboardingPage /> },
      { path: '/', element: <div>Landed on dashboard</div> },
    ],
    { initialEntries: ['/onboarding'] },
  )
  return render(
    <ThemeProvider>
      <AppearanceProvider>
        <RouterProvider router={router} />
      </AppearanceProvider>
    </ThemeProvider>,
  )
}

async function fillNameAndContinue(user: ReturnType<typeof userEvent.setup>, name = 'Jarvis') {
  const input = screen.getByLabelText('What should we call your assistant?')
  await user.clear(input)
  await user.type(input, name)
  await user.click(screen.getByRole('button', { name: 'Continue' }))
}

async function continueThroughWakeWordStep(user: ReturnType<typeof userEvent.setup>) {
  await waitFor(() => {
    expect(screen.getByText('Step 2 of 3 — Wake Word Setup')).toBeInTheDocument()
  })
  await user.click(screen.getByRole('button', { name: 'Continue' }))
  await waitFor(() => {
    expect(screen.getByRole('heading', { name: 'Make it yours' })).toBeInTheDocument()
  })
}

describe('OnboardingPage', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          app_name: 'Chintu',
          default_theme: 'system',
          onboarding_complete: false,
        }),
      }),
    )
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    window.localStorage.clear()
  })

  it('shows a loading state before current settings arrive', () => {
    renderPage()

    expect(screen.getByRole('status')).toHaveTextContent(/loading current settings/i)
  })

  it('prefills step 1 with the current settings, never a hardcoded default', async () => {
    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('What should we call your assistant?')).toHaveValue('Chintu')
    })
    expect(screen.getByText('Step 1 of 3 — Name Your Assistant')).toBeInTheDocument()
  })

  it('prefills the appearance step theme field with the current settings', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('What should we call your assistant?')).toHaveValue('Chintu')
    })

    await fillNameAndContinue(user, 'Chintu')
    await continueThroughWakeWordStep(user)

    expect(screen.getByLabelText('Theme')).toHaveValue('system')
  })

  it('shows an error state when current settings fail to load', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    renderPage()

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Could not load current settings')
    })
  })

  it('walks through all three steps and lands on the dashboard with the entered name/theme', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          app_name: 'Chintu',
          default_theme: 'system',
          onboarding_complete: false,
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          app_name: 'Jarvis',
          default_theme: 'dark',
          onboarding_complete: true,
        }),
      })
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('What should we call your assistant?')).toHaveValue('Chintu')
    })

    await fillNameAndContinue(user, 'Jarvis')
    await continueThroughWakeWordStep(user)

    await user.selectOptions(screen.getByLabelText('Theme'), 'dark')
    await user.click(screen.getByRole('button', { name: 'Get started' }))

    await waitFor(() => {
      expect(screen.getByText('Landed on dashboard')).toBeInTheDocument()
    })

    expect(fetchMock.mock.calls[1]?.[1]).toMatchObject({
      method: 'PATCH',
      body: JSON.stringify({
        app_name: 'Jarvis',
        default_theme: 'dark',
        onboarding_complete: true,
      }),
    })
  })

  it('the wake word step counts simulated detections up to three', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('What should we call your assistant?')).toHaveValue('Chintu')
    })
    await fillNameAndContinue(user, 'Chintu')

    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Say "Hey Chintu" three times so I learn your voice' }),
      ).toBeInTheDocument()
    })

    const simulateButton = screen.getByRole('button', { name: 'Simulate a detection (demo)' })
    await user.click(simulateButton)
    await user.click(simulateButton)
    await user.click(simulateButton)

    expect(screen.getByText('Heard it! (3/3)')).toBeInTheDocument()
  })

  it('skip marks onboarding complete without changing name/theme, and lands on the dashboard', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          app_name: 'Chintu',
          default_theme: 'system',
          onboarding_complete: false,
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          app_name: 'Chintu',
          default_theme: 'system',
          onboarding_complete: true,
        }),
      })
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('What should we call your assistant?')).toHaveValue('Chintu')
    })

    await user.click(screen.getByRole('button', { name: 'Skip for now' }))

    await waitFor(() => {
      expect(screen.getByText('Landed on dashboard')).toBeInTheDocument()
    })

    expect(fetchMock.mock.calls[1]?.[1]).toMatchObject({
      method: 'PATCH',
      body: JSON.stringify({ onboarding_complete: true }),
    })
  })

  it('shows an error message when saving fails, without navigating away', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          app_name: 'Chintu',
          default_theme: 'system',
          onboarding_complete: false,
        }),
      })
      .mockRejectedValueOnce(new Error('network error'))
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('What should we call your assistant?')).toHaveValue('Chintu')
    })

    await fillNameAndContinue(user, 'Chintu')
    await continueThroughWakeWordStep(user)
    await user.click(screen.getByRole('button', { name: 'Get started' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Could not save your settings')
    })
    expect(screen.queryByText('Landed on dashboard')).not.toBeInTheDocument()
  })
})
