import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { NotificationsWidget } from '../../components/dashboard/NotificationsWidget'

describe('NotificationsWidget', () => {
  it('shows illustrative content clearly labeled as a demo preview', () => {
    render(<NotificationsWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Notifications' })).toBeInTheDocument()
    expect(screen.getByText('5 new')).toBeInTheDocument()
    expect(screen.getByText('2 messages, 3 app alerts')).toBeInTheDocument()
    expect(screen.getByText('Demo preview')).toBeInTheDocument()
  })
})
