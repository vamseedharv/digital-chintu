import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ConversationPage } from '../../routes/ConversationPage'
import * as useConversationModule from '../../api/useConversation'
import type { UseConversationResult } from '../../api/useConversation'

vi.mock('../../api/useConversation', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/useConversation')>()
  return { ...actual, useConversation: vi.fn() }
})

function mockResult(overrides: Partial<UseConversationResult> = {}): UseConversationResult {
  return {
    connectionState: 'open',
    voiceState: 'idle',
    statusSnapshot: null,
    turns: [],
    liveMessage: '',
    speakUnavailable: false,
    startListening: vi.fn(),
    ...overrides,
  }
}

describe('ConversationPage', () => {
  it('renders the heading, indicator, and push-to-talk control', () => {
    vi.mocked(useConversationModule.useConversation).mockReturnValue(mockResult())

    render(<ConversationPage />)

    expect(screen.getByRole('heading', { level: 1, name: 'Conversation' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Start listening' })).toBeInTheDocument()
    expect(screen.getByText(/nothing said yet/i)).toBeInTheDocument()
  })

  it('shows an STT-unavailable notice when the status snapshot reports it', () => {
    vi.mocked(useConversationModule.useConversation).mockReturnValue(
      mockResult({
        statusSnapshot: {
          type: 'status',
          wake_word: { enabled: true, listening: false, model: null, reason: null },
          stt: { enabled: true, available: false, model: null, reason: 'not installed' },
          tts: { enabled: true, available: true, voice: 'en_US-lessac-low', reason: null },
        },
      }),
    )

    render(<ConversationPage />)

    expect(screen.getByRole('note')).toHaveTextContent(/speech-to-text isn't available/i)
    expect(screen.getByRole('note')).toHaveTextContent(/not installed/i)
  })

  it('shows a TTS-unavailable notice when speak() failed', () => {
    vi.mocked(useConversationModule.useConversation).mockReturnValue(
      mockResult({ speakUnavailable: true }),
    )

    render(<ConversationPage />)

    expect(screen.getByRole('note')).toHaveTextContent(/spoken responses aren't available/i)
  })

  it('renders transcript turns', () => {
    vi.mocked(useConversationModule.useConversation).mockReturnValue(
      mockResult({
        turns: [
          { id: '1', role: 'user', text: 'hello', at: new Date().toISOString() },
        ],
      }),
    )

    render(<ConversationPage />)

    expect(screen.getByText('hello')).toBeInTheDocument()
  })
})
