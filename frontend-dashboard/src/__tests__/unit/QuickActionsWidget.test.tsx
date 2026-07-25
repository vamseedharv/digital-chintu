import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { QuickActionsWidget } from '../../components/dashboard/QuickActionsWidget'

describe('QuickActionsWidget', () => {
  it('shows illustrative content clearly labeled as a demo preview', () => {
    render(<QuickActionsWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Quick Actions' })).toBeInTheDocument()
    expect(screen.getByText('"Play the news"')).toBeInTheDocument()
    expect(screen.getByText('Demo preview')).toBeInTheDocument()
  })
})
