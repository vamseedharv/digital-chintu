import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { WeatherWidget } from '../../components/dashboard/WeatherWidget'

describe('WeatherWidget', () => {
  it('shows illustrative content clearly labeled as a demo preview', () => {
    render(<WeatherWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Weather' })).toBeInTheDocument()
    expect(screen.getByText('72°F')).toBeInTheDocument()
    expect(screen.getByText('Clear, high of 78° later')).toBeInTheDocument()
    expect(screen.getByText('Demo preview')).toBeInTheDocument()
  })
})
