import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { CalendarWidget } from '../../components/dashboard/CalendarWidget'

describe('CalendarWidget', () => {
  it('shows illustrative content clearly labeled as a demo preview', () => {
    render(<CalendarWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Calendar' })).toBeInTheDocument()
    expect(screen.getByText('2:00 PM')).toBeInTheDocument()
    expect(screen.getByText('Design review with team')).toBeInTheDocument()
    expect(screen.getByText('Demo preview')).toBeInTheDocument()
  })
})
