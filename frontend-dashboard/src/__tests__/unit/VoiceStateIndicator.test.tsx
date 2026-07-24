import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { VoiceStateIndicator } from '../../components/conversation/VoiceStateIndicator'

describe('VoiceStateIndicator', () => {
  it('always shows "Connecting…" while the socket is connecting, regardless of liveMessage', () => {
    render(
      <VoiceStateIndicator voiceState="idle" connectionState="connecting" liveMessage="Ready." />,
    )

    expect(screen.getByRole('status')).toHaveTextContent('Connecting…')
  })

  it('shows the live message when closed', () => {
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
    ['idle', 'Ready.'],
    ['listening', 'Listening for your request.'],
    ['thinking', 'Heard: turn on the lights. Thinking.'],
    ['speaking', 'Speaking: turn on the lights'],
  ] as const)('shows the live message verbatim while connected (%s)', (voiceState, message) => {
    render(
      <VoiceStateIndicator voiceState={voiceState} connectionState="open" liveMessage={message} />,
    )

    expect(screen.getByRole('status')).toHaveTextContent(message)
  })

  it('surfaces the listening-timeout notice once connected', () => {
    render(
      <VoiceStateIndicator
        voiceState="idle"
        connectionState="open"
        liveMessage="No speech detected — speech-to-text may be unavailable, or nothing was heard."
      />,
    )

    expect(screen.getByRole('status')).toHaveTextContent(/no speech detected/i)
  })
})
