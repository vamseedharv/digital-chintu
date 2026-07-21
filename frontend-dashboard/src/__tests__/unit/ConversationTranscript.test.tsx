import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ConversationTranscript } from '../../components/conversation/ConversationTranscript'

describe('ConversationTranscript', () => {
  it('shows an empty state when there are no entries', () => {
    render(<ConversationTranscript entries={[]} />)

    expect(screen.getByText('Nothing yet')).toBeInTheDocument()
  })

  it('renders each transcript entry with its trigger label', () => {
    render(
      <ConversationTranscript
        entries={[
          { id: 1, text: 'turn on the lights', trigger: 'audio' },
          { id: 2, text: "what's the weather", trigger: 'manual' },
          { id: 3, text: 'turn off the lights', trigger: 'browser' },
        ]}
      />,
    )

    expect(screen.getByText('turn on the lights')).toBeInTheDocument()
    expect(screen.getByText('Wake word')).toBeInTheDocument()
    expect(screen.getByText("what's the weather")).toBeInTheDocument()
    expect(screen.getByText('Push-to-talk')).toBeInTheDocument()
    expect(screen.getByText('turn off the lights')).toBeInTheDocument()
    expect(screen.getByText('Browser mic')).toBeInTheDocument()
  })
})
