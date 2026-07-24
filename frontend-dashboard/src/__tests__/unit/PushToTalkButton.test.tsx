import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { PushToTalkButton } from '../../components/conversation/PushToTalkButton'

describe('PushToTalkButton', () => {
  it('calls onPress when clicked while idle and connected', async () => {
    const user = userEvent.setup()
    const onPress = vi.fn()
    render(<PushToTalkButton voiceState="idle" connectionState="open" onPress={onPress} />)

    await user.click(screen.getByRole('button', { name: 'Start listening' }))

    expect(onPress).toHaveBeenCalledTimes(1)
  })

  it('is disabled while a turn is already in progress', () => {
    render(<PushToTalkButton voiceState="listening" connectionState="open" onPress={vi.fn()} />)

    expect(screen.getByRole('button', { name: 'Start listening' })).toBeDisabled()
    expect(screen.getByText('Listening in progress…')).toBeInTheDocument()
  })

  it('is disabled while the socket is not open', () => {
    render(<PushToTalkButton voiceState="idle" connectionState="connecting" onPress={vi.fn()} />)

    expect(screen.getByRole('button', { name: 'Start listening' })).toBeDisabled()
  })
})
