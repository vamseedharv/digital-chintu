import { describe, expect, it } from 'vitest'
import { getGreeting } from '../../components/dashboard/greeting'

function atHour(hour: number): Date {
  return new Date(2024, 0, 1, hour, 0, 0)
}

describe('getGreeting', () => {
  it.each([
    [0, 'dashboard.greeting.night'],
    [4, 'dashboard.greeting.night'],
    [5, 'dashboard.greeting.morning'],
    [11, 'dashboard.greeting.morning'],
    [12, 'dashboard.greeting.afternoon'],
    [16, 'dashboard.greeting.afternoon'],
    [17, 'dashboard.greeting.evening'],
    [20, 'dashboard.greeting.evening'],
    [21, 'dashboard.greeting.night'],
    [23, 'dashboard.greeting.night'],
  ] as const)('at hour %i returns the "%s" translation key', (hour, expected) => {
    expect(getGreeting(atHour(hour))).toBe(expected)
  })
})
