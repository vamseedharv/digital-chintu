import { expect, test } from '@playwright/test'

// Drives the real, shared dev backend and its real /ws/notifications
// WebSocket — not mocked, same "real scheduler + real push" model as
// e2e/reminders.spec.ts, but proving the further hop 029_Notifications
// adds: a fired reminder now shows up live in the in-app notification
// center (bell badge, toast, history panel), not just the Reminders
// widget's own "Notified" badge — end to end through
// NotificationCenterSink -> NotificationBroadcaster -> the browser's real
// WebSocket connection, no mocking anywhere in this path.
// REMINDER_CHECK_INTERVAL_SECONDS=2 for this e2e run (see
// playwright.config.ts) keeps the wait below reasonable — the production
// default (30s) would make this test needlessly slow.

const BACKEND_URL = process.env.PLAYWRIGHT_BACKEND_URL ?? 'http://localhost:8000'

// <input type="datetime-local"> has no seconds precision — the current
// minute, truncated, is always <= the real current time, so a reminder
// created with this value is already "due" the moment it's saved; the
// test only has to wait for the scheduler's next sweep to notice it, not
// for a real deadline to arrive. Same helper as reminders.spec.ts.
function currentDatetimeLocalValue(): string {
  const now = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(
    now.getHours(),
  )}:${pad(now.getMinutes())}`
}

test('a fired reminder is pushed live to the notification bell, toast, and history', async ({
  page,
  request,
}) => {
  await page.goto('/')

  const title = `E2E notification ${Date.now()}`

  try {
    // Scoped to the Reminders widget's own <form> — the Dashboard has
    // several list widgets (To-do, Shopping list, Notes, ...) each with
    // their own "Add" submit button, so an unscoped getByRole('button',
    // { name: 'Add' }) matches more than one element.
    const remindersForm = page.locator('form').filter({ has: page.getByLabel('Reminder title') })
    await remindersForm.getByLabel('Reminder title').fill(title)
    await remindersForm.getByLabel('Remind me at').fill(currentDatetimeLocalValue())
    await remindersForm.getByRole('button', { name: 'Add' }).click()
    await expect(page.getByText(title)).toBeVisible()

    // The real scheduler's due-check sweep fires the reminder;
    // NotificationCenterSink persists it and NotificationBroadcaster
    // pushes it live over /ws/notifications — the bell's unread badge
    // picks this up on its own, with no page reload.
    const bell = page.getByRole('button', { name: /notifications.*unread/i })
    await expect(bell).toBeVisible({ timeout: 20_000 })

    // The toast stack shows the same notification as an ephemeral popup,
    // scoped to its own live region so this doesn't also match the
    // Reminders widget's own row for the same title.
    await expect(page.getByRole('status').filter({ hasText: title })).toBeVisible()

    await bell.click()
    const panel = page.getByRole('dialog', { name: 'Notifications' })
    await expect(panel.getByText(title)).toBeVisible()

    const markReadButton = panel.getByRole('button', { name: `Mark '${title}' as read` })
    await markReadButton.click()
    await expect(markReadButton).not.toBeVisible()
  } finally {
    // This test drives the real, shared dev database — clean up so it
    // doesn't pollute future runs, same reasoning
    // e2e/reminders.spec.ts/e2e/smoke.spec.ts already document for their
    // own mutations.
    const response = await request.get(`${BACKEND_URL}/api/v1/reminders`)
    const body = (await response.json()) as { reminders: { id: number; title: string }[] }
    const created = body.reminders.find((reminder) => reminder.title === title)
    if (created) {
      await request.delete(`${BACKEND_URL}/api/v1/reminders/${created.id}`)
    }

    const notifications = await request.get(`${BACKEND_URL}/api/v1/notifications`)
    const notificationsBody = (await notifications.json()) as {
      notifications: { id: number; title: string }[]
    }
    const createdNotification = notificationsBody.notifications.find((n) => n.title === title)
    if (createdNotification) {
      await request.delete(`${BACKEND_URL}/api/v1/notifications/${createdNotification.id}`)
    }
  }
})
