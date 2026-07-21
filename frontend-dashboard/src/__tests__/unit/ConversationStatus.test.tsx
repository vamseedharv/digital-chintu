import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ConversationStatus } from '../../components/conversation/ConversationStatus'

describe('ConversationStatus', () => {
  it('announces a connecting state via role=status', () => {
    render(
      <ConversationStatus connectionState="connecting" pipelineState="idle" errorMessage={null} />,
    )

    expect(screen.getByRole('status')).toHaveTextContent('Connecting…')
  })

  it('shows a reconnect hint when disconnected', () => {
    render(<ConversationStatus connectionState="closed" pipelineState="idle" errorMessage={null} />)

    expect(screen.getByRole('status')).toHaveTextContent(/reload the page to reconnect/i)
  })

  it('announces the idle pipeline state when connected', () => {
    render(<ConversationStatus connectionState="open" pipelineState="idle" errorMessage={null} />)

    expect(screen.getByRole('status')).toHaveTextContent(/idle/i)
  })

  it('announces the listening state', () => {
    render(
      <ConversationStatus connectionState="open" pipelineState="listening" errorMessage={null} />,
    )

    expect(screen.getByRole('status')).toHaveTextContent(/listening/i)
  })

  it('announces the thinking state', () => {
    render(
      <ConversationStatus connectionState="open" pipelineState="thinking" errorMessage={null} />,
    )

    expect(screen.getByRole('status')).toHaveTextContent(/thinking/i)
  })

  it('announces the speaking state', () => {
    render(
      <ConversationStatus connectionState="open" pipelineState="speaking" errorMessage={null} />,
    )

    expect(screen.getByRole('status')).toHaveTextContent(/speaking/i)
  })

  it('surfaces an error message via role=alert', () => {
    render(
      <ConversationStatus
        connectionState="open"
        pipelineState="idle"
        errorMessage="Speech-to-text unavailable"
      />,
    )

    expect(screen.getByRole('alert')).toHaveTextContent('Speech-to-text unavailable')
  })

  it('renders no alert when there is no error', () => {
    render(<ConversationStatus connectionState="open" pipelineState="idle" errorMessage={null} />)

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})
