import { expect, test } from '@playwright/test'

// Fully network-mocked (WebSocket via page.routeWebSocket, REST via
// page.route) — this suite never talks to the real backend voice pipeline,
// so it doesn't need the `voice` extras or a microphone/speaker on the
// machine running it. That's also what makes it safe to run cross-browser
// and at a mobile viewport (see playwright.config.ts's project list) unlike
// e2e/smoke.spec.ts, which drives one real, shared dev backend and is
// chromium-only + serial for that reason.

// A minimal valid WAV file (silence) — just needs to be structurally
// acceptable to an <audio> element, not audible content.
const SILENT_WAV_BASE64 =
  'UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA='

test('a full push-to-talk turn: listening -> transcript -> thinking -> speaking/idle', async ({
  page,
}) => {
  let sendToPage: ((data: string) => void) | null = null

  await page.routeWebSocket(/\/ws\/conversation$/, (ws) => {
    sendToPage = (data: string) => ws.send(data)
    ws.send(
      JSON.stringify({
        type: 'status',
        wake_word: { enabled: true, listening: true, model: 'hey_jarvis', reason: null },
        stt: { enabled: true, available: true, model: 'tiny.en', reason: null },
        tts: { enabled: true, available: true, voice: 'en_US-lessac-low', reason: null },
      }),
    )
    ws.onMessage(() => {
      // No client -> server messages are expected (see
      // docs/features/014_Conversation_UI.md) — nothing to do here.
    })
  })

  await page.route('**/api/v1/wake-word/trigger', async (route) => {
    await route.fulfill({
      json: {
        model: null,
        confidence: 1,
        trigger: 'manual',
        detected_at: new Date().toISOString(),
      },
    })
    // Mirrors what the real ConversationRuntime does: forward the wake
    // event it just published to over the socket.
    sendToPage?.(
      JSON.stringify({
        type: 'listening_started',
        trigger: 'manual',
        detected_at: new Date().toISOString(),
      }),
    )
  })

  await page.route('**/api/v1/tts/speak', async (route) => {
    await route.fulfill({
      contentType: 'audio/wav',
      body: Buffer.from(SILENT_WAV_BASE64, 'base64'),
    })
  })

  await page.goto('/conversation')

  await expect(page.getByRole('heading', { level: 1, name: 'Conversation' })).toBeVisible()

  const status = page.getByRole('status')
  await expect(status).toHaveText(/ready/i, { timeout: 10_000 })

  await page.getByRole('button', { name: 'Start listening' }).click()
  await expect(status).toHaveText(/listening/i)

  sendToPage?.(
    JSON.stringify({
      type: 'transcript',
      text: 'turn on the lights',
      confidence: 0.92,
      transcribed_at: new Date().toISOString(),
      trigger: 'manual',
    }),
  )

  // "turn on the lights" appears twice once the echoed assistant turn lands
  // (once prefixed "You said:", once "Assistant said:") — scope to the
  // user's turn specifically to avoid a strict-mode ambiguity.
  await expect(
    page.getByRole('listitem').filter({ hasText: 'You said: turn on the lights' }),
  ).toBeVisible()

  // "thinking" is real but can be too brief to reliably catch here (TTS
  // synthesis of this short mocked WAV is near-instant) — covered
  // deterministically instead in useConversation.test.ts, which controls
  // the speak() promise's timing directly. Autoplay policy also varies by
  // browser/context: the turn may land on "speaking" or skip straight back
  // to "ready" if playback was blocked — either way it must not get stuck.
  await expect(status).toHaveText(/ready|speaking/i, { timeout: 10_000 })
})

test('shows a pipeline-unavailable notice when STT/TTS are not available', async ({ page }) => {
  await page.routeWebSocket(/\/ws\/conversation$/, (ws) => {
    ws.send(
      JSON.stringify({
        type: 'status',
        wake_word: { enabled: true, listening: false, model: null, reason: 'no microphone' },
        stt: { enabled: true, available: false, model: null, reason: 'pywhispercpp not installed' },
        tts: { enabled: true, available: false, voice: null, reason: 'piper-tts not installed' },
      }),
    )
  })

  await page.goto('/conversation')

  await expect(page.getByRole('note').first()).toContainText(/speech-to-text isn't available/i)
  await expect(page.getByRole('note').last()).toContainText(/spoken responses aren't available/i)
})
