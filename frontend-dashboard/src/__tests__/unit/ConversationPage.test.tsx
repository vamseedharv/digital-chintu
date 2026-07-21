import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, Outlet, RouterProvider } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { ConversationPage } from '../../routes/ConversationPage'
import type { AppShellContext } from '../../app/AppShell'
import type { UseConversationResult } from '../../api/useConversation'

const useConversationMock = vi.fn<() => UseConversationResult>()
vi.mock('../../api/useConversation', () => ({
  useConversation: () => useConversationMock(),
}))

function ParentWithContext({ appName = 'Chintu' }: { appName?: string }) {
  const health: AppShellContext['health'] = {
    kind: 'success',
    data: { status: 'ok', app_name: appName, environment: 'test' },
  }
  return <Outlet context={{ health, appName } satisfies AppShellContext} />
}

function renderConversationPage(appName?: string) {
  const router = createMemoryRouter([
    {
      path: '/',
      element: <ParentWithContext appName={appName} />,
      children: [{ index: true, element: <ConversationPage /> }],
    },
  ])

  return render(<RouterProvider router={router} />)
}

function baseResult(overrides: Partial<UseConversationResult> = {}): UseConversationResult {
  return {
    connectionState: 'open',
    pipelineState: 'idle',
    transcript: [],
    errorMessage: null,
    isSpeaking: false,
    micCaptureSupported: false,
    isRecording: false,
    startPushToTalk: vi.fn().mockResolvedValue(undefined),
    stopPushToTalk: vi.fn().mockResolvedValue(undefined),
    ...overrides,
  }
}

describe('ConversationPage', () => {
  it('personalizes the heading with the configured assistant name', () => {
    useConversationMock.mockReturnValue(baseResult())

    renderConversationPage('Jarvis')

    expect(screen.getByRole('heading', { level: 1, name: 'Talk to Jarvis' })).toBeInTheDocument()
  })

  it('renders the current pipeline state and transcript', () => {
    useConversationMock.mockReturnValue(
      baseResult({
        pipelineState: 'listening',
        transcript: [{ id: 1, text: 'turn on the lights', trigger: 'audio' }],
      }),
    )

    renderConversationPage()

    // Both the status indicator and the busy VoiceControlButton read
    // "Listening…" while the pipeline is active — a deliberate, reinforcing
    // duplication, not a bug, so both are expected here.
    expect(screen.getAllByText('Listening…')).toHaveLength(2)
    expect(screen.getByText('turn on the lights')).toBeInTheDocument()
  })

  it('surfaces a pipeline error', () => {
    useConversationMock.mockReturnValue(
      baseResult({ errorMessage: 'Speech-to-text may be unavailable' }),
    )

    renderConversationPage()

    expect(screen.getByRole('alert')).toHaveTextContent('Speech-to-text may be unavailable')
  })

  it('calls startPushToTalk when the button is pressed', async () => {
    const startPushToTalk = vi.fn().mockResolvedValue(undefined)
    useConversationMock.mockReturnValue(baseResult({ startPushToTalk }))
    const user = userEvent.setup()

    renderConversationPage()
    await user.click(screen.getByRole('button', { name: /press to talk/i }))

    expect(startPushToTalk).toHaveBeenCalledTimes(1)
  })

  it('calls stopPushToTalk when clicked while recording', async () => {
    const stopPushToTalk = vi.fn().mockResolvedValue(undefined)
    useConversationMock.mockReturnValue(
      baseResult({ micCaptureSupported: true, isRecording: true, stopPushToTalk }),
    )
    const user = userEvent.setup()

    renderConversationPage()
    await user.click(screen.getByRole('button', { name: /recording/i }))

    expect(stopPushToTalk).toHaveBeenCalledTimes(1)
  })
})
