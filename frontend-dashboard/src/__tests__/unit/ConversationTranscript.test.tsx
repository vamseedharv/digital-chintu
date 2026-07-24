import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ConversationTranscript } from '../../components/conversation/ConversationTranscript'
import type { ConversationTurn } from '../../api/useConversation'

describe('ConversationTranscript', () => {
  it('shows an empty-state hint when there are no turns yet', () => {
    render(<ConversationTranscript turns={[]} />)

    expect(screen.getByText(/nothing said yet/i)).toBeInTheDocument()
  })

  it('renders each turn with a role-labeled prefix for screen readers', () => {
    const turns: ConversationTurn[] = [
      { id: '1', role: 'user', text: 'turn on the lights', at: new Date().toISOString() },
      { id: '2', role: 'assistant', text: 'turn on the lights', at: new Date().toISOString() },
    ]
    render(<ConversationTranscript turns={turns} />)

    expect(screen.getByText('You said:')).toBeInTheDocument()
    expect(screen.getByText('Assistant said:')).toBeInTheDocument()
    expect(screen.getAllByText('turn on the lights')).toHaveLength(2)
  })
})
