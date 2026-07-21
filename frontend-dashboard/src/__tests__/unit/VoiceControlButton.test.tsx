import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { VoiceControlButton } from '../../components/conversation/VoiceControlButton'

describe('VoiceControlButton', () => {
  it('shows "Press to talk" when idle and enabled', () => {
    render(
      <VoiceControlButton
        pipelineState="idle"
        disconnected={false}
        micCaptureSupported={false}
        isRecording={false}
        onStart={() => {}}
        onStop={() => {}}
      />,
    )

    const button = screen.getByRole('button', { name: /press to talk/i })
    expect(button).toBeEnabled()
  })

  it('calls onStart when clicked and not recording', async () => {
    const user = userEvent.setup()
    const onStart = vi.fn()

    render(
      <VoiceControlButton
        pipelineState="idle"
        disconnected={false}
        micCaptureSupported={false}
        isRecording={false}
        onStart={onStart}
        onStop={() => {}}
      />,
    )
    await user.click(screen.getByRole('button', { name: /press to talk/i }))

    expect(onStart).toHaveBeenCalledTimes(1)
  })

  it('is disabled while the connection is down', () => {
    render(
      <VoiceControlButton
        pipelineState="idle"
        disconnected
        micCaptureSupported={false}
        isRecording={false}
        onStart={() => {}}
        onStop={() => {}}
      />,
    )

    expect(screen.getByRole('button')).toBeDisabled()
  })

  it('shows a busy state and disables itself while listening', () => {
    render(
      <VoiceControlButton
        pipelineState="listening"
        disconnected={false}
        micCaptureSupported={false}
        isRecording={false}
        onStart={() => {}}
        onStop={() => {}}
      />,
    )

    const button = screen.getByRole('button', { name: /listening/i })
    expect(button).toBeDisabled()
  })

  it('shows a muted caption when mic capture is unsupported', () => {
    render(
      <VoiceControlButton
        pipelineState="idle"
        disconnected={false}
        micCaptureSupported={false}
        isRecording={false}
        onStart={() => {}}
        onStop={() => {}}
      />,
    )

    expect(screen.getByText(/using the server's microphone/i)).toBeInTheDocument()
  })

  it('shows no fallback caption when mic capture is supported', () => {
    render(
      <VoiceControlButton
        pipelineState="idle"
        disconnected={false}
        micCaptureSupported
        isRecording={false}
        onStart={() => {}}
        onStop={() => {}}
      />,
    )

    expect(screen.queryByText(/using the server's microphone/i)).not.toBeInTheDocument()
  })

  it('shows a recording label and calls onStop when clicked while recording', async () => {
    const user = userEvent.setup()
    const onStop = vi.fn()

    render(
      <VoiceControlButton
        pipelineState="idle"
        disconnected={false}
        micCaptureSupported
        isRecording
        onStart={() => {}}
        onStop={onStop}
      />,
    )

    const button = screen.getByRole('button', { name: /recording/i })
    expect(button).toBeEnabled()
    await user.click(button)

    expect(onStop).toHaveBeenCalledTimes(1)
  })
})
