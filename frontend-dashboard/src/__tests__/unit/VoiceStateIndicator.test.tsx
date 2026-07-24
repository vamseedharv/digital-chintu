import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { VoiceStateIndicator } from '../../components/conversation/VoiceStateIndicator'

describe('VoiceStateIndicator', () => {
  it('shows a connecting message while the socket is not open', () => {
    render(
      <VoiceStateIndicator voiceState="idle" connectionState="connecting" liveMessage="" />,
    )

    expect(screen.getByRole('status')).toHaveTextContent('Connecting…')
  })

  it('shows the disconnected live message when closed', () => {
    render(
      <VoiceStateIndicator
        voiceState="idle"
        connectionState="closed"
        liveMessage="Disconnected from the voice pipeline. Reconnecting…"
      />,
    )

    expect(screen.getByRole('status')).toHaveTextContent('Disconnected from the voice pipeline')
  })

  it.each([
    ['idle', 'Ready'],
    ['listening', 'Listening…'],
    ['thinking', 'Thinking…'],
    ['speaking', 'Speaking…'],
  ] as const)('shows "%s" -> "%s" once connected', (voiceState, label) => {
    render(
      <VoiceStateIndicator voiceState={voiceState} connectionState="open" liveMessage="" />,
    )

    expect(screen.getByRole('status')).toHaveTextContent(label)
  })
})
