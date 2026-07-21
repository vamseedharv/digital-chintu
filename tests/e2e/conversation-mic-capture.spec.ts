import { expect, test } from '@playwright/test'

// Chromium's fake-device flags give getUserMedia a synthetic audio/video
// device and auto-grant the permission prompt — real, non-mocked
// getUserMedia + MediaRecorder + AudioContext code paths run in this file,
// only the backend itself (the WS connection and the upload endpoint) is
// mocked, same as conversation.spec.ts's other tests. A separate file
// (rather than a describe block in conversation.spec.ts) because
// `launchOptions` can only be overridden via `test.use()` at file top-level
// — Playwright needs it to pick a worker with the right browser flags.
test.use({
  launchOptions: {
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'],
  },
  permissions: ['microphone'],
})

test('recording and stopping uploads real captured audio to /conversation/listen', async ({
  page,
}) => {
  let listenRequestBody: Buffer | null = null

  await page.routeWebSocket('**/api/v1/conversation/ws', (ws) => {
    ws.send(JSON.stringify({ type: 'state', state: 'idle' }))
  })
  await page.route('**/api/v1/conversation/listen', async (route) => {
    listenRequestBody = route.request().postDataBuffer()
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ accepted: true, reason: null }),
    })
  })

  await page.goto('/conversation')
  await expect(page.getByText(/idle — say the wake word/i)).toBeVisible()

  const button = page.getByRole('button', { name: /press to talk/i })
  await button.click()
  await expect(page.getByRole('button', { name: /recording/i })).toBeVisible()

  await page.getByRole('button', { name: /recording/i }).click()

  await expect.poll(() => listenRequestBody !== null).toBe(true)
  expect(listenRequestBody?.length ?? 0).toBeGreaterThan(0)
  await expect(page.getByRole('button', { name: /press to talk/i })).toBeVisible()
})
