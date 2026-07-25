import { expect, test } from '@playwright/test'

// Drives the real, shared dev backend (not sandboxed like the unit/
// integration suites, and not network-mocked like conversation.spec.ts)
// — same model as e2e/smoke.spec.ts, but its own file since this is a
// focused smoke test for one feature's create-and-fire happy path, not a
// general app smoke check. `REMINDER_CHECK_INTERVAL_SECONDS=2` for this
// e2e run (see playwright.config.ts) keeps the wait below reasonable —
// the production default (30s) would make this test needlessly slow.

const BACKEND_URL = process.env.PLAYWRIGHT_BACKEND_URL ?? 'http://localhost:8000'

// <input type="datetime-local"> has no seconds precision — the current
// minute, truncated, is always <= the real current time, so a reminder
// created with this value is already "due" the moment it's saved; the
// test only has to wait for the scheduler's next sweep to notice it, not
// for a real deadline to arrive.
function currentDatetimeLocalValue(): string {
  const now = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(
    now.getHours(),
  )}:${pad(now.getMinutes())}`
}

test('creating a reminder due now gets fired by the real scheduler job', async ({
  page,
  request,
}) => {
  await page.goto('/')

  const title = `E2E reminder ${Date.now()}`

  try {
    await page.getByLabel('Reminder title').fill(title)
    await page.getByLabel('Remind me at').fill(currentDatetimeLocalValue())
    await page.getByRole('button', { name: 'Add' }).click()

    await expect(page.getByText(title)).toBeVisible()

    // The real scheduler's due-check sweep (app/core/reminders/runtime.py)
    // marks it fired; the widget's own periodic poll (useReminders.ts,
    // every 5s) then picks up fired_at and shows the "Notified" badge —
    // proving the create-and-fire path end to end through the real app,
    // not a mocked one.
    await expect(page.getByText('Notified')).toBeVisible({ timeout: 20_000 })
  } finally {
    // This test drives the real, shared dev database, not a sandboxed
    // one — clean up so it doesn't pollute future runs, same reasoning
    // e2e/smoke.spec.ts already documents for its own mutations.
    const response = await request.get(`${BACKEND_URL}/api/v1/reminders`)
    const body = (await response.json()) as { reminders: { id: number; title: string }[] }
    const created = body.reminders.find((reminder) => reminder.title === title)
    if (created) {
      await request.delete(`${BACKEND_URL}/api/v1/reminders/${created.id}`)
    }
  }
})
