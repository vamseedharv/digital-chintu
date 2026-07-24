import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { RangeField } from '../../components/ui/RangeField'

describe('RangeField', () => {
  it('associates the label with the range input', () => {
    render(
      <RangeField
        label="Wake word sensitivity"
        valueLabel="50%"
        min={0}
        max={1}
        step={0.05}
        value={0.5}
        onChange={() => {}}
      />,
    )

    const input = screen.getByLabelText('Wake word sensitivity')
    expect(input).toHaveAttribute('type', 'range')
    expect(input).toHaveValue('0.5')
  })

  it('shows a human-readable value label next to the label', () => {
    render(
      <RangeField label="Wake word sensitivity" valueLabel="80%" value={0.8} onChange={() => {}} />,
    )

    expect(screen.getByText('80%')).toBeInTheDocument()
  })

  it('renders an optional description', () => {
    render(
      <RangeField
        label="Wake word sensitivity"
        description="Higher means fewer false wakes but more missed ones."
        valueLabel="50%"
        value={0.5}
        onChange={() => {}}
      />,
    )

    expect(
      screen.getByText('Higher means fewer false wakes but more missed ones.'),
    ).toBeInTheDocument()
  })

  it('calls onChange as the user drags the slider', () => {
    const onChange = vi.fn()
    render(
      <RangeField label="Wake word sensitivity" valueLabel="50%" value={0.5} onChange={onChange} />,
    )

    // fireEvent.change is the reliable way to drive a native range input in
    // jsdom — user-event's pointer/keyboard APIs don't actually move it.
    fireEvent.change(screen.getByLabelText('Wake word sensitivity'), { target: { value: '0.8' } })

    expect(onChange).toHaveBeenCalled()
  })

  it('has a visible keyboard focus ring, like every other interactive control', () => {
    render(
      <RangeField label="Wake word sensitivity" valueLabel="50%" value={0.5} onChange={() => {}} />,
    )

    expect(screen.getByLabelText('Wake word sensitivity')).toHaveClass('focus-visible:ring-2')
  })
})
