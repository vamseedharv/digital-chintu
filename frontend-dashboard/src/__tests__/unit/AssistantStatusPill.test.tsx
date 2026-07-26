import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { AssistantStatusPill } from '../../components/dashboard/AssistantStatusPill'
import * as useConversationModule from '../../api/useConversation'
import * as useSettingsModule from '../../api/useSettings'
import type { UseConversationResult } from '../../api/useConversation'
import type { UseSettingsResult } from '../../api/useSettings'

vi.mock('../../api/useConversation', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/useConversation')>()
  return { ...actual, useConversation: vi.fn() }
})

vi.mock('../../api/useSettings', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/useSettings')>()
  return { ...actual, useSettings: vi.fn() }
})

function mockConversation(overrides: Partial<UseConversationResult> = {}): UseConversationResult {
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

function mockSettings(overrides: Partial<UseSettingsResult> = {}): UseSettingsResult {
  return {
    state: { kind: 'loading' },
    saveState: { kind: 'idle' },
    save: vi.fn(),
    ...overrides,
  }
}

describe('AssistantStatusPill', () => {
  it('shows the wake word once settings have loaded and the pipeline is idle', () => {
    vi.mocked(useConversationModule.useConversation).mockReturnValue(mockConversation())
    vi.mocked(useSettingsModule.useSettings).mockReturnValue(
      mockSettings({
        state: {
          kind: 'success',
          data: {
            app_name: 'Chintu',
            default_theme: 'system',
            onboarding_complete: true,
            wake_word: 'Hey Chintu',
            wake_word_enabled: true,
            stt_enabled: true,
            tts_enabled: true,
            tts_voice: 'en_US-lessac-low',
            wake_word_model: 'hey_jarvis',
            wake_word_sensitivity: 0.5,
            stt_model: 'tiny.en',
            default_language: 'en-US',
            color_theme: 'aurora_violet',
            glow_intensity: 'balanced',
            motion_energy: 'dynamic',
            photo_frame_enabled: true,
          },
        },
      }),
    )

    render(<AssistantStatusPill />)

    expect(screen.getByRole('status')).toHaveTextContent('Ready — say "Hey Chintu"')
  })

  it('falls back to a generic ready message before settings load', () => {
    vi.mocked(useConversationModule.useConversation).mockReturnValue(mockConversation())
    vi.mocked(useSettingsModule.useSettings).mockReturnValue(mockSettings())

    render(<AssistantStatusPill />)

    expect(screen.getByRole('status')).toHaveTextContent('Ready.')
  })

  it('shows listening/thinking/speaking while a turn is in progress', () => {
    vi.mocked(useSettingsModule.useSettings).mockReturnValue(mockSettings())

    vi.mocked(useConversationModule.useConversation).mockReturnValue(
      mockConversation({ voiceState: 'listening' }),
    )
    const { rerender } = render(<AssistantStatusPill />)
    expect(screen.getByRole('status')).toHaveTextContent('Listening…')

    vi.mocked(useConversationModule.useConversation).mockReturnValue(
      mockConversation({ voiceState: 'thinking' }),
    )
    rerender(<AssistantStatusPill />)
    expect(screen.getByRole('status')).toHaveTextContent('Thinking…')

    vi.mocked(useConversationModule.useConversation).mockReturnValue(
      mockConversation({ voiceState: 'speaking' }),
    )
    rerender(<AssistantStatusPill />)
    expect(screen.getByRole('status')).toHaveTextContent('Speaking…')
  })

  it('shows connecting/disconnected states regardless of voice state', () => {
    vi.mocked(useSettingsModule.useSettings).mockReturnValue(mockSettings())

    vi.mocked(useConversationModule.useConversation).mockReturnValue(
      mockConversation({ connectionState: 'connecting' }),
    )
    const { rerender } = render(<AssistantStatusPill />)
    expect(screen.getByRole('status')).toHaveTextContent('Connecting…')

    vi.mocked(useConversationModule.useConversation).mockReturnValue(
      mockConversation({ connectionState: 'closed' }),
    )
    rerender(<AssistantStatusPill />)
    expect(screen.getByRole('status')).toHaveTextContent('Disconnected')
  })
})
