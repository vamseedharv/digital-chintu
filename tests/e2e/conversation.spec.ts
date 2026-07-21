import { expect, test } from '@playwright/test'
import type { WebSocketRoute } from '@playwright/test'

// Builds a minimal, valid 16-bit mono WAV so the mocked
// POST /api/v1/tts/speak response is real, playable audio — the frontend
// doesn't need piper-tts installed for this smoke test, only a well-formed
// response.
function createMinimalWav(): Buffer {
  const sampleRate = 16000
  const numSamples = 160
  const dataSize = numSamples * 2
  const buffer = Buffer.alloc(44 + dataSize)

  buffer.write('RIFF', 0, 'ascii')
  buffer.writeUInt32LE(36 + dataSize, 4)
  buffer.write('WAVE', 8, 'ascii')
  buffer.write('fmt ', 12, 'ascii')
  buffer.writeUInt32LE(16, 16)
  buffer.writeUInt16LE(1, 20) // PCM
  buffer.writeUInt16LE(1, 22) // mono
  buffer.writeUInt32LE(sampleRate, 24)
  buffer.writeUInt32LE(sampleRate * 2, 28) // byte rate
  buffer.writeUInt16LE(2, 32) // block align
  buffer.writeUInt16LE(16, 34) // bits per sample
  buffer.write('data', 36, 'ascii')
  buffer.writeUInt32LE(dataSize, 40)

  return buffer
}

// Fully replaces the real WebSocket connection (no `connectToServer()`
// call) and scripts a complete turn client-side — this is what makes it a
// *mocked* conversation turn: no wake-word/STT/TTS backend dependencies are
// exercised, only the frontend's handling of the message protocol
// ConversationHub defines (see backend/app/core/voice/conversation_hub.py
// and docs/features/014_Conversation_UI.md).
test('conversation page reflects a full mocked wake -> listen -> think -> transcript -> speak -> idle turn', async ({
  page,
}) => {
  let serverSocket: WebSocketRoute | undefined

  await page.route('**/api/v1/tts/speak', (route) =>
    route.fulfill({ status: 200, contentType: 'audio/wav', body: createMinimalWav() }),
  )

  await page.routeWebSocket('**/api/v1/conversation/ws', (ws) => {
    serverSocket = ws
    // The real ConversationHub sends this immediately on connect too — see
    // ConversationHub.register().
    ws.send(JSON.stringify({ type: 'state', state: 'idle' }))
  })

  await page.goto('/conversation')

  await expect(page.getByRole('heading', { level: 1 })).toContainText('Talk to')
  await expect(page.getByText(/idle — say the wake word/i)).toBeVisible()
  await expect(page.getByText('Nothing yet')).toBeVisible()

  await expect.poll(() => serverSocket !== undefined).toBe(true)
  const ws = serverSocket
  if (!ws) throw new Error('conversation WebSocket was never connected')

  ws.send(JSON.stringify({ type: 'state', state: 'listening' }))
  await expect(page.getByText('Listening…').first()).toBeVisible()

  ws.send(JSON.stringify({ type: 'state', state: 'thinking' }))
  await expect(page.getByText('Thinking…')).toBeVisible()

  ws.send(
    JSON.stringify({ type: 'transcript', text: 'turn on the lights', trigger: 'audio' }),
  )
  await expect(page.getByText('turn on the lights')).toBeVisible()
  await expect(page.getByText('Wake word', { exact: true })).toBeVisible()

  ws.send(JSON.stringify({ type: 'state', state: 'speaking' }))
  ws.send(JSON.stringify({ type: 'speak', text: 'turn on the lights' }))
  await expect(page.getByText('Speaking…').first()).toBeVisible()

  ws.send(JSON.stringify({ type: 'state', state: 'idle' }))
  await expect(page.getByText(/idle — say the wake word/i)).toBeVisible()
})

test('conversation page surfaces a pipeline error over the WebSocket', async ({ page }) => {
  let serverSocket: WebSocketRoute | undefined

  await page.routeWebSocket('**/api/v1/conversation/ws', (ws) => {
    serverSocket = ws
    ws.send(JSON.stringify({ type: 'state', state: 'idle' }))
  })

  await page.goto('/conversation')
  await expect(page.getByText(/idle — say the wake word/i)).toBeVisible()

  await expect.poll(() => serverSocket !== undefined).toBe(true)
  const ws = serverSocket
  if (!ws) throw new Error('conversation WebSocket was never connected')

  // The real ConversationHub sends exactly this shape when no transcript
  // arrives within the timeout (STT unavailable) — see
  // ConversationHub._await_transcript_or_timeout.
  ws.send(
    JSON.stringify({
      type: 'error',
      message: 'No transcript received — speech-to-text may be unavailable.',
    }),
  )

  await expect(page.getByRole('alert')).toContainText(/speech-to-text may be unavailable/i)
})
