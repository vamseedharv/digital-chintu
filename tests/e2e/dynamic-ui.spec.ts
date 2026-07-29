import { expect, test } from '@playwright/test'

// Drives the real, shared dev backend — 030_Dynamic_UI's user-configurable
// dashboard layout (show/hide widgets, persisted via
// GET/PATCH /api/v1/settings' dashboard_layout field, not a new storage
// mechanism). Drag-reordering itself is covered at the unit level
// (frontend-dashboard/src/__tests__/unit/DashboardLayoutSection.test.tsx,
// which exercises framer-motion's Reorder.Group/Item wiring directly) and
// was verified manually in a real browser (see docs/features/030_Dynamic_UI.md's
// Manual QA) — a synthetic mouse-event drag sequence against Framer
// Motion's own pointer-based drag detection proved too timing-sensitive
// to keep as a reliable, non-flaky E2E assertion, so this smoke test
// focuses on the show/hide + persistence path instead, which is both the
// simpler interaction and the one most worth proving end to end through
// a real save/reload cycle.

const BACKEND_URL = process.env.PLAYWRIGHT_BACKEND_URL ?? 'http://localhost:8000'

test('hiding a widget on the Settings page removes it from the dashboard, and persists', async ({
  page,
  request,
}) => {
  try {
    await page.goto('/settings')

    await expect(page.getByRole('button', { name: 'Hide Weather' })).toBeVisible()
    await page.getByRole('button', { name: 'Hide Weather' }).click()
    await expect(page.getByRole('button', { name: 'Show Weather' })).toBeVisible()

    await page.getByRole('button', { name: 'Save', exact: true }).click()
    await expect(page.getByText('Saved.', { exact: true })).toBeVisible()

    await page.goto('/')
    await expect(page.getByRole('heading', { name: 'Reminders' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Weather' })).not.toBeVisible()

    // Persists across a reload — proving it's a real, saved setting, not
    // just in-memory component state.
    await page.reload()
    await expect(page.getByRole('heading', { name: 'Reminders' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Weather' })).not.toBeVisible()
  } finally {
    // This test drives the real, shared dev database — restore the
    // default layout afterward, same reasoning every other mutating test
    // in this suite already documents for its own cleanup.
    const response = await request.get(`${BACKEND_URL}/api/v1/settings`)
    const body = (await response.json()) as {
      dashboard_layout: { id: string; visible: boolean }[]
    }
    const restored = body.dashboard_layout.map((item) =>
      item.id === 'weather' ? { ...item, visible: true } : item,
    )
    await request.patch(`${BACKEND_URL}/api/v1/settings`, {
      data: { dashboard_layout: restored },
    })
  }
})
