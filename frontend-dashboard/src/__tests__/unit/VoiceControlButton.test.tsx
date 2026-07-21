import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { VoiceControlButton } from '../../components/conversation/VoiceControlButton'

describe('VoiceControlButton', () => {
  it('shows "Press to talk" when idle and enabled', () => {
    render(<VoiceControlButton pipelineState="idle" disconnected={false} onTrigger={() => {}} />)

    const button = screen.getByRole('button', { name: /press to talk/i })
    expect(button).toBeEnabled()
  })

  it('calls onTrigger when clicked', async () => {
    const user = userEvent.setup()
    const onTrigger = vi.fn()

    render(<VoiceControlButton pipelineState="idle" disconnected={false} onTrigger={onTrigger} />)
    await user.click(screen.getByRole('button', { name: /press to talk/i }))

    expect(onTrigger).toHaveBeenCalledTimes(1)
  })

  it('is disabled while the connection is down', () => {
    render(<VoiceControlButton pipelineState="idle" disconnected onTrigger={() => {}} />)

    expect(screen.getByRole('button')).toBeDisabled()
  })

  it('shows a busy state and disables itself while listening', () => {
    render(
      <VoiceControlButton pipelineState="listening" disconnected={false} onTrigger={() => {}} />,
    )

    const button = screen.getByRole('button', { name: /listening/i })
    expect(button).toBeDisabled()
  })
})
